# 广告图 OCR 服务（中英文识别 + 版面分析 + 艺术字增强 + Web 页面）

面向“广告图片文字识别”的一体化服务：接收中英文混合的广告图（含艺术字/花体字、双栏排版、深色底白字等复杂情况），输出结构化文字 JSON（全文 + 版面块 + 行级坐标），并内置一个零依赖的单文件网页（`web/index.html`）用于预览、画框与结果导出。

后端与前端已打通：启动 `ocr_service.py` 后，直接打开 `http://127.0.0.1:8000` 就是完整可用的识别工作台；也支持命令行批量识别、HTTP API、并发压测等纯后端用法。

---

## 一、功能特性

- 中英文混排识别：`rapidocr`（PP-OCRv6 轻量模型，CPU 可跑，模型随 pip 包分发，总量约几十 MB）
- 版面分析：文本行 → 段落块 → 阅读顺序（自动处理双栏 / 竖排场景），结果带块级与行级坐标
- 艺术字 / 花体字增强：Otsu / 自适应二值化、反色、CLAHE、锐化多种变体；初次识别结果偏少时自动补跑
- 多策略结果合并：IoU + 文本相似度去重，避免增强变体导致重复行
- 并发安全：信号量限流（默认同时推理 4 个）+ 异步任务队列，**5 个以上用户同时访问也能按序排队不崩**
- 同步 / 异步双接口，异步带真实进度（percent / stage / message）可轮询
- 统一 JSON 响应（`{"code","message","data"}`），方便前端接与二次开发
- 附赠：命令行批量工具、零依赖 HTTP 客户端示例、并发压测脚本、样例图生成器、网页前端

---

## 二、目录结构

```
test/
├── ocr_core.py            推理核心（解码/预处理/增强/版面/JSON 组装）
├── ocr_layout.py          版面算法（纯算法、无第三方依赖、可单测）
├── ocr_service.py         FastAPI 服务（限流 + 同步/异步接口 + 挂载前端页面）
├── ocr_cli.py             命令行批量 OCR（进度条 + JSON/美化输出）
├── client_demo.py         最小 HTTP 客户端（仅标准库 urllib，前端对接可参照）
├── requirements.txt       依赖清单
├── README.md              本文档
├── web/
│   ├── index.html         单文件网页（拖拽/批量/同步异步/画框/JSON 复制）
│   └── (运行日志等运行时文件会自动生成，可删)
├── samples/               预生成样例图（广告图：中英混合/艺术字/双栏）
├── tools/
│   ├── make_sample.py     生成测试用广告样例图
│   └── stress_test.py     并发压测（模拟多用户）
└── tests/
    └── test_layout.py    版面算法单元测试
```

---

## 三、环境要求

- Python 3.9+（本机已验证 3.11 / Windows）
- 无需 GPU，纯 CPU 即可推理；Windows / Linux / macOS 均可
- 首次运行会自动使用 rapidocr 内置模型（PP-OCRv6），无需手动下载模型文件

---

## 四、安装依赖

```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

依赖总览（完整版见 `requirements.txt`）：

| 包 | 用途 |
| --- | --- |
| `rapidocr>=2.0,<4.0` | 核心 OCR 引擎（自带 PP-OCRv6 模型，内含检测/识别/方向分类） |
| `onnxruntime` | CPU 推理运行时 |
| `opencv-python-headless` | 图像预处理（二值化/CLAHE/缩放等） |
| `numpy` / `Pillow` | 矩阵与图像基础 |
| `fastapi` / `uvicorn[standard]` / `python-multipart` | HTTP 服务与文件上传 |
| `pydantic>=2.0` | 参数校验/构建 |
| `tqdm` | CLI 进度条（可选） |
| `onnxruntime-gpu` | 可选 GPU 加速（与 onnxruntime 二选一，替换安装） |

安装完成后建议先跑一次快速自测（见第八节），确认引擎能正常加载。

---

## 五、快速开始（使用重点）

### 1) 命令行批量识别（不需要起服务）

```bash
# 单张图片，美化 JSON 输出
python ocr_cli.py samples/sample_ad_1.png --pretty

# 一个目录里所有图片，结果写入文件
python ocr_cli.py samples/ -o result.json

# 通配符 + 强制艺术字增强 + 4 线程并发
python ocr_cli.py ads/*.png --enhance always --workers 4

# 常用参数
#   --enhance auto|always|never   艺术字增强策略（auto=按需）
#   --lang ch|en                  识别语言（ch=中英混合，默认）
#   --read-mode auto|row|column   阅读顺序
#   --layout-off                  关闭版面分析
#   --min-conf 0.4                最低置信度
#   --max-side 2400 --max-mp 6    图像缩放上限
#   --pretty / -o out.json        输出格式
```

### 2) 启动 HTTP 服务（网页 + API）

```bash
cd test
python ocr_service.py --host 127.0.0.1 --port 8000 --preload
```

- `--preload`：启动时立即加载模型（推荐；否则首次请求时加载，会慢几秒）
- 成功启动会看到日志：`前端页面已挂载: .../test/web （访问 / 即可打开识别页面）`
- 然后浏览器打开 **http://127.0.0.1:8000/** —— 这就是完整的前端工作台

### 3) 网页端使用（重点）

服务启动后打开 `http://127.0.0.1:8000/` 即可：

- **上传**：把图片拖到虚线框，或点击选择（支持 `png/jpg/jpeg/webp/bmp/tif/tiff`）；
  - 可一次选择/拖入 **多张图片**（批量模式），选择后会在图片区显示缩略胶囊，可点击切换、逐张确认；
- **模式**：右上角切换「同步」 / 「异步」：
  - 同步：一张图一次请求，等结果（简单直接）
  - 批量（多图）时推荐异步：后台为每张图创建任务，统一轮询，界面显示 `已完成 k/N（成功 x）`；
- **参数面板**：可调「增强变体数（艺术字）」、`min_confidence` 等；增强策略默认 auto（识别结果偏少时自动二值化补识别）
- **结果页**：
  - 「版面标注」：SVG 叠加检测框（可点击联动）；勾选「显示图片」可看原文
  - 「JSON」：结构化结果，可一键复制给程序使用
  - 批量结果：底部进度条 + 成功/失败统计，「前一张/后一张」翻页查看
- **主题**：右上角按钮在 浅色 / 深色 / 跟随系统 间切换并记忆
- **服务地址**：默认留空=跟随当前网页地址（推荐，本地与公网都可用）
  - 若用 `file://` 直接打开 `web/index.html`，需在「服务地址」填 `http://127.0.0.1:8000`；
  - 远程/公网访问时**不要填 `127.0.0.1:8000`**（那会指向访问者自己的电脑），留空即可。

### 4) 可选的开发辅助

```bash
# 生成演示样例图（输出到 samples/）
python tools/make_sample.py samples

# 运行版面算法单元测试
python -m unittest discover -s tests -v

# 并发压测（先启动服务）：
python tools/stress_test.py --count 10 --workers 5

# 最小 HTTP 客户端示例（同步）
python client_demo.py --url http://127.0.0.1:8000/api/v1/ocr --file samples/sample_ad_1.png
```

---

## 六、HTTP API 参考（均返回 JSON，统一 `{"code","message","data"}`）

### 同步接口 —— 单张图片一次返回

```
POST /api/v1/ocr   (multipart/form-data)
  file:   图片文件（png/jpg/jpeg/webp/bmp/tif/tiff，≤15MB）
  params: 可选 JSON 字符串，如 {"enhance_mode":"always","lang":"ch"}
```

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ocr \
  -F "file=@samples/sample_ad_1.png" \
  -F 'params={"enhance_mode":"auto"}'
```

### 异步接口 —— 大图 / 高并发推荐

```
POST /api/v1/ocr/async                → {"data":{"job_id":"...","poll_url":"/api/v1/ocr/jobs/..."}}
GET  /api/v1/ocr/jobs/{job_id}         → status(queued/running/done/failed)+progress+result
```

轮询 `poll_url`，`status=done` 时 `result` 与同步接口 `data` 结构一致；`status=failed` 时带 `error.code`。

### 查询接口

```
GET /api/v1/health   引擎状态（引擎已加载、运行/排队数、已处理数）
GET /api/v1/info    当前配置与依赖版本
```

### `params` 白名单字段

| 字段 | 取值 | 说明 |
| --- | --- | --- |
| `enhance_mode` | `auto` / `always` / `never` | 艺术字-花体字增强策略 |
| `read_mode` | `auto` / `row` / `column` | 阅读顺序 |
| `layout_mode` | `auto` / `off` | 版面分析 |
| `lang` | `ch` / `en` | 语言（ch=中英混合） |
| `min_confidence` | 0-1 | 低于置信度丢弃（默认 0.4） |
| `max_variants` | 0-3 | 增强变体数上限 |

---

## 七、响应 JSON 结构（同步接口 `data` 字段）

```json
{
  "image":   {"width":1200,"height":560},
  "strategy": "direct+enhanced(3)",
  "text":    "全文（按阅读顺序）…",
  "blocks":  [
    { "index":0, "type":"text", "bbox":[220,40,980,150], "confidence":0.97,
      "text":"该块的拼接文本",
      "lines":[ {"text":"产线","confidence":0.98,"source":"direct","bbox":[[x,y],[x,y],[x,y],[x,y]]} ] }
  ],
  "stats":  { "elapsed_ms":812, "steps_ms":{...}, "n_lines":12, "n_blocks":4, "backend":"rapidocr(PP-OCRv6)" }
}
```

- `未检出任何文本`不报错：返回空 `text` 与空 `blocks`（不会返回 500）
- 出错时 `code` 非 0，HTTP 状态码 4xx/5xx，如 503（排队超时）、504（单图超时）、400（非法输入）

---

## 八、性能与并发（5+ 用户场景）

- 服务内**同时推理上限默认 4**（环境变量 `OCR_MAX_CONCURRENCY`），超过上限自动排队（`OCR_QUEUE_TIMEOUT` 默认 30s，超时返回 503）——这就是“同时来 5 个用户也不会崩”的机制。
- 单张图先等比缩放（最长边 ≤2400px、总像素 ≤6MP），控制推理时长；艺术字增强仅在识别结果过少/特殊背景时自动启用。
- 引擎在进程内单例共享；多并发部署可 `--workers N`（注意每 worker 一份模型内存）。
- GPU 可选：装 `onnxruntime-gpu` 后自动使用 CUDA。

---

## 九、常用环境变量

| 环境变量 | 默认 | 说明 |
| --- | --- | --- |
| `OCR_MAX_CONCURRENCY` | 4 | 同时推理上限（排队；建议与 CPU 核数匹配） |
| `OCR_QUEUE_TIMEOUT` | 30 | 排队超时（秒 → 503） |
| `OCR_TIMEOUT` | 90 | 单张图上推测超时（秒 → 504） |
| `OCR_UPLOAD_MB` | 15 | 上传大小上限（MB） |
| `OCR_MAX_SIDE` / `OCR_MAX_MP` | 2400 / 6 | 图像缩放上限（px / 百万像素） |
| `OCR_ENHANCE` | auto | 艺术字增强策略（auto/always/never） |
| `OCR_MAX_VARIANTS` | 3 | 增强变体数上限 |
| `OCR_JOB_TTL` / `OCR_MAX_JOBS` | 1800 / 1000 | 异步任务保留时长秒 / 任务数上限 |
| `OCR_LANG` | ch | 默认语言 |
| `CORS_ORIGINS` | `*` | 允许跨域来源（逗号分隔） |
| `HOST` / `PORT` | 127.0.0.1 / 8000 | 监听地址 |

---

## 十、常见问题（FAQ）

**Q：同一台电脑能打开，另一台（局域网/公网）提示“离线”，检查 `127.0.0.1:8000”？**
A：这是把后端地址写死成 `127.0.0.1:8000` 的旧行为遗留。请用**同源**方式：把「服务地址」留空（页面会自动跟随当前访问来源），浏览器 `Ctrl+F5` 强刷即可。

**Q：页面右上角一直“离线”？**
- 确认本机 8000 的服务在跑：`curl http://127.0.0.1:8000/api/v1/health`
- 若访问方式是`file://` 直接打开网页，需要手动在本页面服务地址填 `http://127.0.0.1:8000`（并确保 CORS 已放行，默认 `*`）

**Q：批量上传多张图片，识别慢？**
- 默认同时推理 4 张，其余按序排队：页面上进度条会实时显示“已完成 k / n”，等待即可；如需更快可调大 `OCR_MAX_CONCURRENCY`（注意 CPU 负荷与内存）

**Q：遇到“rapidocr 返回结果无法解析？”**
- 那是旧版本对“空结果（未检出文本）”误判的 bug，已修复为空结果；若仍出现，请确认 `rapidocr` 版本 >= 3.9（`pip show rapidocr`）

**Q：怎么让它公网可访问（cpolar）？**
- 把隧道指向本机 `8000`，顺着日志拿到公网地址形如 `https://xxxx.r23.cpolar.top`，打开即可看到页面（后端已挂载 `/`）：
  - cpolar 隧道 → `http://127.0.0.1:8000` → 整站暴露
  - 注意免费版随机域名重启后会变；公网无鉴权，正式使用建议加 Basic 认证或套网关

**Q：QQ/微信 内直接打开打不开/乱码？**
- 建议用系统自带浏览器打开；若为局域网访问，确保防火墙放行 8000 端口

---

## 十一、验证命令（一行看是否正常）

```bash
python ocr_cli.py samples/sample_ad_1.png --pretty        # 命令行冒烟
python -m unittest discover -s tests -v                  # 单元测试
python tools/make_sample.py samples                    # 重新生成样例
python tools/stress_test.py --count 20 --workers 5       # 压测（需服务启动）
```
