# 广告图 OCR 后端（中英文 + 版面分析 + 艺术字增强）

面向“广告图片文字识别”的后端实现：接收中英文混合的广告图（含艺术字/花体字、双栏排版、深色底白字等复杂情况），输出结构化文字 JSON（全文 + 版面块 + 行级坐标），便于前端渲染与二次处理。

## 特性
- 中英文混排识别：rapidocr（PP-OCRv5 轻量模型，CPU 可跑，模型总量约 10-20MB）
- 版面分析：文本行 → 段落块 → 阅读顺序（自动识别双栏/竖排场景）
- 艺术字/花体字增强：Otsu / 自适应二值化、反色、CLAHE、锐化 多种变体；识别结果偏少时自动启用
- 多策略结果去重合并（IoU + 文本相似度）
- 并发安全：信号量限流 + 异步任务队列，5 个以上用户同时访问也能排队不崩
- 统一 JSON 响应 + 进度回报（异步接口轮询）
- 附带 CLI 批量工具、HTTP 客户端示例、并发压测脚本
- 附带零依赖前端演示页（web/index.html，单文件，见 web/README.md）

## 目录结构
    ocr_core.py            推理核心（预处理/增强/版面分析/JSON 组装）
    ocr_layout.py          版面算法（纯 Python，可单测）
    ocr_service.py         FastAPI 服务（并发限流 + 同步/异步接口）
    ocr_cli.py             命令行批量 OCR
    client_demo.py         最小 HTTP 客户端（仅标准库，前端对接参照）
    tools/make_sample.py   生成测试用广告样例图
    tools/stress_test.py   并发压测脚本
    tests/test_layout.py   版面算法单元测试

## 环境
- Python 3.9+（已在 3.11 验证）
- 无需 GPU，CPU 即可推理；Windows / Linux / macOS 均可

## 安装与依赖
在目标环境（如 fukesong）执行：
        pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

依赖包清单（requirements.txt）：
    rapidocr>=2.0,<4.0     核心引擎（自动带 PP-OCRv5 模型，pypi 清华源加速即可）
    onnxruntime>=1.17      推理运行时（CPU）
    opencv-python-headless>=4.8
    numpy>=1.24,<3.0
    Pillow>=10.0
    fastapi>=0.110；uvicorn[standard]>=0.29；python-multipart>=0.0.9；pydantic>=2.0
    tqdm>=4.60             （可选，CLI 进度条）

## 快速开始
### 1) 命令行批量识别
    python ocr_cli.py samples/sample_ad_1.png --pretty
    python ocr_cli.py samples/ -o result.json
    python ocr_cli.py ads/*.png --enhance always --workers 4
### 2) 启动 HTTP 服务
    python ocr_service.py --host 127.0.0.1 --port 8000 --preload
### 3) 生成实验样例（可选）
    python tools/make_sample.py samples
### 4) 打开前端演示页（可选）
    python ocr_service.py --host 127.0.0.1 --port 8000 --preload   # 另一个终端
    # 浏览器直接打开 web/index.html；或：
    cd web && python -m http.server 8080   # 访问 http://127.0.0.1:8080/index.html

## HTTP API（均返回 JSON）
### 同步接口
POST /api/v1/ocr   （multipart/form-data）
    file:   图片（png/jpg/jpeg/webp/bmp/tif/tiff，默认≤15MB）
    params: 可选 JSON 字符串，如 {"enhance_mode":"always","lang":"ch"}

    curl -X POST http://127.0.0.1:8000/api/v1/ocr -F "file=@samples/sample_actor_1.png" -F "params={\"enhance_mode\":\"auto\"}"
### 异步接口（大图/高并发时推荐）
    POST /api/v1/ocr/async            → 返回 {"job_id":"...","poll_url":"..."}
    GET  /api/v1/ocr/jobs/{job_id}   → 轮询 status(queued/running/done/failed)+progress+result
### 生产属性
    GET /api/v1/health     健康检查（引擎已加载、运行/排队数）
    GET /api/v1/info       当前配置与依赖版本

## 响应 JSON 结构（同步接口 data 字段）
{
      "image":   {"width":1200,"height":560},
      "strategy":"direct+enhanced(3)",
      "text":    "全文（按阅读顺序）…",
      "blocks": [
        { "index":0, "type":"text", "bbox":[220,40,980,150], "confidence":0.97,
          "text":"该块的拼接文本",
          "lines":[ {"text":"产线","confidence":0.98,"source":"direct","bbox":[[x,y],[x,y],[x,y],[x,y]]} ]}
      ],
      "stats": {"elapsed_ms":812,"steps_ms":{},"n_lines":12,"n_blocks":4,"backend":"rapidocr(PP-OCRv5)"}
}
顶层统一：{"code":0,"message":"ok","data":{...}}；错误时 code 非 0 且附带 HTTP 状态码。

## 并发与性能
- 服务内"同时推理"上限默认 4（OCR_MAX_CONCURRENCY），超出自动排队（OCR_QUEUE_TIMEOUT 默认 30s），排队超时返回 503——即"同时 5 个用户也不会崩"。
- 单张图先等比缩放（最长边≤2400px，总像素≤6MP），控制推理耗时。
- 引擎进程内单例；onnxruntime 自带线程并发；多进程部署可加 --workers。
- 增强/艺术字开关：OCR_ENHANCE=auto 时仅在识别过少时启用变体（省时间）。
- GPU 可选：安装 onnxruntime-gpu 则自动用 CUDA。

## 常用环境变量
    OCR_MAX_CONCURRENCY  同时运行推理上限（默认 4）
    OCR_QUEUE_TIMEOUT    排队超时秒（默认 30）
    OCR_TIMEOUT          单张推理超时秒（默认 90）
    OCR_MAX_SIDE         最长边上限 px（默认 2400）
    OCR_MAX_MP           像素上限 百万像素（默认 6）
    OCR_ENHANCE          auto/always/never 艺术字增强策略（默认 auto）
    OCR_MAX_VARIANTS     增强变体数上限（默认 3）
    CORS_ORIGINS         跨域来源，默认 *

## 前端对接建议
- 简单场景：浏览器 fetch 直接 POST /api/v1/ocr，一次性拿结果；
- 商业化场景：POST /api/v1/ocr/async 拿 job_id，setInterval 轮询 job 状态并用 progress 画进度条；
  done 后把 data.blocks 的 bbox 画到画布/canvas 上即可实现“框选 + 文字高亮”。
- Python 侧参考 client_demo.py（纯标准库 urllib，无额外依赖）。

## 验证命令
    python -m unittest discover -s tests
    python tools/make_sample.py
    python ocr_cli.py samples/sample_ad_1.png --pretty
    python ocr_service.py --port 8000 --preload
    python client_demo.py --url http://127.0.0.1:8000/api/v1/ocr --file samples/sample_ad_1.png
    python tools/stress_test.py --count 10 --workers 5
