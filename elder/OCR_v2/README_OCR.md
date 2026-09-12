# 广告图 OCR + 语音识别服务（图片 / 音频 / 视频 一站式文字识别）

面向移动端与网页端的一体化文字识别服务：**图片 OCR（中英文广告图 + 版面分析 + 艺术字增强）**、**音频语音转写**、**视频文字识别（音频优先 + 抽帧降级）**，统一输出结构化 JSON。内置一个单文件网页（`web/index.html`），支持拖拽/批量/拍照/录音/视频上传，手机开箱即用。

后端与前端已打通：启动服务后，手机或电脑浏览器直接打开 `http://127.0.0.1:8000` 即可使用；也提供命令行、HTTP API、并发压测等纯后端用法。

---

> **📖 这是 OCR / ASR / Video 文字识别模块的详细文档。**
> 系统整体说明、端到端使用、A1 广告风险检测 → 看 [根 README](../README.md)。

---

## 一、功能特性

- **图片 OCR**：中英文混排识别（`rapidocr` PP-OCRv6 轻量模型，CPU 可跑，模型随 pip 包分发）
  - 版面分析：文本行 → 段落块 → 阅读顺序（双栏 / 竖排场景），结果带块级与行级坐标
  - 艺术字 / 花体字增强：Otsu/自适应二值化、反色、CLAHE、锐化多种变体自动补跑
  - 多策略结果合并：IoU + 文本相似度去重，避免增强变体重复行
- **语音识别（ASR）**：`faster-whisper`（CTranslate2，CPU int8 即可流畅跑小模型）
  - 支持 `mp3/wav/m4a/aac/flac/ogg/opus/amr/wma/webm` 等常用音频
  - 网页端支持**录音上传**（MediaRecorder）与**本地文件选择** / 拖拽
  - VAD 过滤静音、beam=1、重复惩罚，精度 / 速度均衡；可指定语言（auto/zh/en）
- **视频识别**：**先抽音轨转写**；若「没有音轨 / 转写出文字太少（默认 <20 字）/ 置信度低」，自动**抽帧降级做图片 OCR**（默认 ≤3 帧且均匀分布，兼顾速度）
- **手机端**：图片支持 `capture="environment"` **拍照上传**；独占一个响应式网页
- 同步 / 异步双接口；异步带真实进度（percent/stage/message）可轮询
- 并发安全：OCR 推理池 + ASR 推理池 + 视频独立信号量，**5 个以上用户同时访问按序排队不崩**
- 统一 JSON：`{"code","message","data"}`，错误码分层（400 参数 / 4xx 媒体 / 5xx 引擎）
- 附赠：命令行批量工具、零依赖 HTTP 客户端示例、并发压测脚本、样例图生成器

---

## 二、目录结构

```
OCR/
├── ocr_core.py               图片推理核心（解码/预处理/增强/版面/JSON 组装）
├── ocr_layout.py             版面算法（纯算法、无第三方依赖、可单测）
├── asr_core.py               语音转写核心（faster-whisper 懒加载 + 并发池）
├── video_core.py             视频识别核心（音频优先 + 抽帧降级策略）
├── media_utils.py            媒体工具（音频解码 16k 单声道 wav / 抽帧 / 时长探测）
├── ocr_service.py            FastAPI 服务（限流 + 同步/异步接口 + 挂载前端页面）
├── requirements.txt          依赖清单
├── README.md                 本文档
├── models/                   离线模型（随程序分发，优先加载，无需联网下载）
│   ├── ocr/                  PP-OCRv6 检测/识别/方向分类 ONNX（约 30MB）
│   └── asr/faster-whisper-base/  语音模型（约 141MB）
├── web/
│   └── index.html            单文件网页（图片/拍照/语音/视频，同步异步，画框，JSON 复制）
├── tools/
│   ├── ocr_cli.py            命令行批量 OCR（进度条 + JSON 输出）
│   ├── client_demo.py        最小 HTTP 客户端示例（仅标准库 urllib）
│   ├── make_sample.py        生成测试用广告样例图
│   ├── stress_test.py        并发压测（模拟多用户）
│   └── test_layout.py        版面算法单元测试
└── (运行时自动生成: .cache/ 模型缓存 · logs/ 日志 · .tmp/ 临时媒体)
```

> 根目录只保留三类识别功能直接依赖的脚本；辅助脚本统一在 `tools/`。
> `samples/` 位于仓库根目录 (`D:\\FuKeSong\\samples\`,与 `elder/` 同级),示例命令里的 `../../../samples/...` 均指该目录；在 `elder/OCR_v2/` 下执行时按相对路径写。
> `models/ocr/` 已随 git 提交；`models/asr/`（约 138MB）超过 GitHub 单文件限制未入库，本地保留即可，打包分发时务必一并带上。

---

## 三、环境要求

- Python 3.9+（本机已验证 3.11 / Windows；Linux/macOS 同理）
- CPU 即可推理，无需 GPU；有 NVIDIA 显卡可换 GPU 加速
- ffmpeg：推荐装 `imageio-ffmpeg`（自带二进制，零配置）；系统装了 ffmpeg 也可直接用
- **模型已随程序分发，离线可用**：OCR 与语音模型都在 `models/` 内，启动即用，不会联网下载
  - OCR：`models/ocr/*.onnx`（rapidocr 通过 `Global.model_root_dir` 优先加载）
  - 语音：`models/asr/faster-whisper-base/`（faster-whisper 直接按本地目录加载）
  - 若目录缺失，才回退到联网下载（缓存到 `.cache/`，可用 `ASR_MODEL_DIR` 指定）

---

## 四、安装依赖

```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

依赖总览（完整版见 `requirements.txt`）：

| 包 | 用途 |
| --- | --- |
| `rapidocr>=2.0,<4.0` | 图片 OCR 引擎（自带 PP-OCRv6：检测/识别/方向分类） |
| `faster-whisper>=1.1,<2.0` | 语音转写引擎（CTranslate2，自动携带 av/ctranslate2 等） |
| `imageio-ffmpeg>=0.5` | 内置 ffmpeg：音频解码 / 视频抽帧（无需系统 ffmpeg） |
| `onnxruntime` | CPU 推理运行时（图片 OCR） |
| `opencv-python-headless` | 图像预处理（二值化 / CLAHE / 缩放 / 视频帧解码） |
| `numpy` / `Pillow` | 矩阵与图像基础 |
| `fastapi` / `uvicorn[standard]` / `python-multipart` | HTTP 服务与文件上传 |
| `tqdm` | CLI 进度条（可选） |
| `onnxruntime-gpu` | 可选 GPU 加速（与 onnxruntime 二选一） |

安装完成后建议先跑一次冒烟（见第十一节）。

---

## 五、快速开始（重点：如何使用）

### 1) 命令行批量识别图片（无需启动服务）

```bash
# 单张图片，美化 JSON 输出
python tools/ocr_cli.py ../../../samples/sample_ad_1.png --pretty

# 一个目录所有图片，结果写入文件
python tools/ocr_cli.py ../../../samples/ -o result.json

# 通配符 + 强制艺术字增强 + 4 线程并发
python tools/ocr_cli.py ads/*.png --enhance always --workers 4

# 常用参数
#   --enhance auto|always|never   艺术字增强策略（auto=按需）
#   --lang ch|en                  识别语言（ch=中英混合，默认）
#   --read-mode auto|row|column   阅读顺序
#   --layout-off                  关闭版面分析
#   --min-conf 0.4                最低置信度
#   --max-side 2400 --max-mp 6    图像缩放上限
```

### 5.2) 启动 HTTP 服务（网页 + API 二合一）

```bash
cd OCR
python ocr_service.py --host 127.0.0.1 --port 8000 --preload
# 或者用 uvicorn：
# uvicorn ocr_service:app --host 127.0.0.1 --port 8000
```

- `--preload`：启动时立即加载 OCR 引擎（推荐；否则首次请求再加载会慢几秒）
- 日志出现 `前端页面已挂载: .../web （访问 / 即可打开识别页面）` 即成功
- 浏览器打开 **http://127.0.0.1:8000/** —— 就是完整工作台

### 5.3) 网页版使用（重点）

打开 `http://127.0.0.1:8000/`（手机/电脑均可）：

1. **选择任务类型**：左侧工具栏顶部切换「图片识别」/「语音识别」/「视频识别」，上传区与参数面板随类型联动：
   - 图片：增强策略、阅读顺序、版面分析、置信度下限、增强变体数
   - 语音：识别语言（自动 / 中文 / 英文）
   - 视频：额外可选「抽帧帧数」（1~8，默认 3）
2. **上传方式**：
   - 图片识别：只显示「上传图片（拖拽/点击）」与 **「拍照上传」**（手机后置摄像头，`capture="environment"`）
   - 语音识别：只显示「上传音频（拖拽/点击）」与 **「开始录音」**（录完自动转写）
   - 视频识别：只显示「上传本地视频（拖拽/点击）」与 **「录制视频上传」**（摄像头录制，不支持 MediaRecorder 的设备自动回退到系统录像）
3. **执行模式**：左侧「同步」 / 「异步」
   - 同步：一次一个文件直接等结果（简单直观）
   - 异步：创建任务号后轮询进度；**多文件批量上传时推荐异步**（界面显示 `已完成 k/N`，网页不会卡死）
4. **识别图片按钮**：点击后开始识别；完成后：
   - 图片：「版面标注」画框可点击联动、「全文 JSON」、分段
   - 语音/视频：「分段」Tab 展示转写每段起止时间与置信度；视频还列出「抽帧画面」识别记录
   - 左下角显示每类文件的识别历史（垃圾桶可删除单项）
5. **参数面板**：左侧「识别参数」区域已加宽，滑块（置信度、变体数、抽帧数）实时显示当前数值
6. **主题**：右上角浅色 / 深色 / 跟随系统切换并记忆

> 用 `file://` 直接双击 `web/index.html` 打开时，需要手动在页面「服务地址」填 `http://127.0.0.1:8000`；通过服务打开则留空即可（自动跟随当前页面地址，局域网 / 公网通用）。

### 5.4) 开发辅助工具

```bash
# 生成演示样例图（输出到 samples/）
python tools/make_sample.py ../../../samples

# 运行版面算法单元测试
python -m unittest tools.test_layout -v

# 并发压测（先启动服务）
python tools/stress_test.py --count 10 --workers 5

# 最小 HTTP 客户端示例（图片 OCR）
python tools/client_demo.py --url http://127.0.0.1:8000/api/v1/ocr --file ../../../samples/test1.jpg
```

---

## 六、HTTP API 参考（返回统一 JSON `{"code","message","data"}`）

### 6.1 图片 OCR

```text
POST /api/v1/ocr            同步：直接返回识别结果
POST /api/v1/ocr/async      异步：返回 {job_id, poll_url}
GET  /api/v1/ocr/jobs/{job_id}   轮询任务（status=queued/running/done/failed + progress）
```

表单字段：`file`（图片，≤15MB，png/jpg/jpeg/webp/bmp/tif/tiff）、`params`（可选 JSON 字符串）。

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ocr \
  -F "file=@../../../samples/test1.jpg" \
  -F 'params={"enhance_mode":"auto"}'
```

### 6.2 语音识别（ASR）

```text
POST /api/v1/asr            同步
POST /api/v1/asr/async      异步（轮询同 /api/v1/ocr/jobs/{job_id}）
```

`file` 支持常见音频（≤60MB，见 `ASR_LANG` etc）；`params` 支持 `{"lang":"auto|zh|en"}`。

```bash
# 本机音频文件
curl -X POST http://127.0.0.1:8000/api/v1/asr \
  -F "file=@../../../samples/test.mp3" -F 'params={"lang":"auto"}'
```

### 6.3 视频识别

```text
POST /api/v1/video          同步
POST /api/v1/video/async    异步
```

`file` 格式：mp4/mkv/avi/mov/webm/flv/wmv/m4v/ts/mts/3gp（≤60MB）；
`params` 支持：`{"lang":"auto|zh|en","max_frames":3,"min_text_chars":20,"force_frames":false}`。

```bash
curl -X POST http://127.0.0.1:8000/api/v1/video \
  -F "file=@../../../samples/test.mp4" -F 'params={"lang":"zh","max_frames":3}'
```

策略说明：先 `ffmpeg` 抽音轨，ASR 转写；若 **音轨缺失 / 文字 <20 字 / 平均置信度 <0.5**，则均匀抽帧（默认≤3帧，`VIDEO_MAX_FRAMES`/`MEDIA_MAX_MB` 可调）逐帧 OCR 补齐；二者皆有则标记 `mode="audio+frames"`。

### 6.4 其他接口

```text
GET /api/v1/health      引擎状态（已加载、运行/排队/完成计数）
GET /api/v1/info        配置 + 版本 + 全部接口列表
GET /api/v1/ocr/jobs/{job_id}   任务轮询（also alias /api/v1/jobs/{job_id}）
```

### 6.5 `params` 白名单（图片）

| 字段 | 取值 | 说明 |
| --- | --- | --- |
| `enhance_mode` | `auto`/`always`/`never` | 艺术字花体字增强策略 |
| `read_mode` | `auto`/`row`/`column` | 阅读顺序 |
| `layout_mode` | `auto`/`off` | 版面分析开关 |
| `lang` | `ch`/`en` | 语言 |
| `min_confidence` | 0~1 | 置信度下限（默认 0.4） |
| `max_variants` | 0~3 | 增强变体数上限 |
| `max_image_side` / `max_megapixels` | int / float | 图像缩放上限 |

### 6.6 错误码速查

| code | 含义 |
| --- | --- |
| 0 | 成功 |
| 40001 | 参数/格式非法（含不支持扩展名） |
| 40002 | 媒体解码失败（损坏 / 无音轨 / 缺 ffmpeg） |
| 40401 | 任务不存在或已过期 |
| 50001~50003 | 引擎内部错误（OCR / ASR 业务异常） |
| 50300~50304 | 服务忙 / 后端缺失 / 模型加载失败 / 排队或超时 |
| 50401 | 单文件处理超时 |

---

## 七、响应 JSON 示例

### 7.1 图片 OCR（`data` 字段）

```json
{
  "image":   {"width":1200,"height":560},
  "strategy": "direct+enhanced(3)",
  "text": "全文（按阅读顺序）…",
  "blocks":  [
    { "index":0, "type":"text", "bbox":[220,40,980,150], "confidence":0.97,
      "text":"该块拼接文本",
      "lines":[ {"text":"商品","confidence":0.98,"source":"direct","bbox":[[x,y],[x,y],[x,y],[x,y]]} ] }
  ],
  "stats":  { "elapsed_ms":812, "steps_ms":{...}, "n_lines":12, "n_blocks":4, "backend":"rapidocr(PP-OCRv6)" }
}
```

### 7.2 语音识别（`data` 字段）

```json
{
  "text": "这里是推销保健品…",
  "segments": [ {"start":0.0,"end":3.0,"text":"这里是推销保健品…","confidence":0.49} ],
  "n_segments": 1,
  "confidence": 0.49,
  "lang": "auto|zh|en",
  "engine": "faster-whisper(base|cpu:int8)",
  "elapsed_s": 2.4,
  "duration_s": 3.43,
  "dur_audio": 3.44
}
```

### 7.3 视频识别（`data` 字段）

```json
{
  "type": "video",
  "mode": "audio+frames",            // audio | frames | audio+frames | none
  "duration_s": 3.43,
  "text": "[语音] …\n[画面 1.2s] 大促文字…",
  "audio": { ...同 7.2... },
  "frames": [ {"time_s":0.57,"text":"…","n_lines":8,"elapsed_ms":1604} ],
  "stats": { "total_ms":5986, "n_frames":2, "strategy":"audio优先，…" }
}
```

未识别出文字不报错：返回空 `text`/空数组，不会返回 500。

---

## 八、性能与并发（5+ 用户场景）

- **OCR 池**：同时推理上限默认 6（`OCR_MAX_CONCURRENCY`），超出排队（`OCR_QUEUE_TIMEOUT` 默认 30s，超时 503）
- **ASR 池**：独立信号量默认 3（`ASR_MAX_CONCURRENCY`），排队超时 30s
- **视频池**：独立信号量默认 3（`VIDEO_MAX_CONCURRENT`）
- **真并发而非排队**：faster-whisper 默认 `num_workers=1` 会把并发转写串行化，本项目已设为 `num_workers=ASR_WORKERS`（CTranslate2 `inter_threads`），多个语音请求可真正并行；OCR 的 onnxruntime 会话本身支持并发 `Run`
- **CPU 线程配比**：每任务线程数默认按「核数 ÷ 并发数」自动均分（`OCR_CPU_THREADS` / `ASR_CPU_THREADS`），避免多请求互相抢满 CPU 导致“看起来在排队”
- 图片先等比缩放（最长边 ≤2400px / ≤6MP）控制时长；艺术字增强仅在结果偏少时启用
- ASR 用 `base` 模型 + VAD + beam=1 保证速度：3 秒音频约 2~4 秒内完成转写；视频抽帧默认 ≤3 帧
- 实测（本机 2 逻辑核）：单条语音 4.2s，两条并发墙钟 5.9s（各约 3.2s 完成），确认并行生效
- 引擎进程内单例共享；多进程部署可用 `uvicorn --workers N`（每 worker 一份模型内存，按机器内存决定 N）
- 大批量（多图/多音/多视频）：用异步接口逐个创建任务并发轮询，界面不卡死

---

## 九、常用环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `OCR_MAX_CONCURRENCY` | 6 | 图片同时推理上限（CPU 核数左右） |
| `OCR_CPU_THREADS` | 0（自动） | 每次 OCR 推理的 onnxruntime 线程数，0=核数÷并发数 |
| `OCR_QUEUE_TIMEOUT` | 30 | 图片排队超时秒数 → 503 |
| `OCR_TIMEOUT` | 90 | 单图处理超时 → 504 |
| `OCR_UPLOAD_MB` | 15 | 图片上传上限 MB |
| `OCR_ENHANCE`/`OCR_MAX_VARIANTS` | auto/3 | 艺术字增强默认策略与变体数 |
| `ASR_MODEL` | base | faster-whisper 模型（tiny/base/small/medium） |
| `ASR_DEVICE`/`ASR_COMPUTE` | auto/int8 | 设备与计算精度 |
| `ASR_WORKERS`/`ASR_MAX_CONCURRENCY` | 3 | ASR 并发上限 |
| `ASR_NUM_WORKERS` | 同 `ASR_WORKERS` | CTranslate2 并行 worker 数（决定并发转写能否真并行） |
| `ASR_CPU_THREADS` | 0（自动） | 每个 ASR worker 的 CPU 线程数，0=核数÷worker 数 |
| `ASR_MODEL_DIR` | `models/asr` | 模型目录（离线优先，缺失时才联网下载） |
| `ASR_LOCAL_DIR` | `models/asr/faster-whisper-base` | 离线语音模型目录，存在则直接加载 |
| `ASR_LANG` | auto | 默认识别语言 |
| `VIDEO_MAX_FRAMES` | 3 | 抽帧上限 |
| `VIDEO_MAX_CONCURRENT` | 3 | 视频任务并发 |
| `VIDEO_MIN_TEXT_CHARS`/`VIDEO_ASR_CONF_THR` | 20/0.5 | 降级判定阈值 |
| `MEDIA_MAX_MB` | 60 | 音频/视频上传上限 MB |
| `CORS_ORIGINS` | * | 跨域白名单（逗号分隔） |
| `HOST`/`PORT` | 127.0.0.1/8000 | 监听地址 |

---

## 十、部署模式

本项目默认按**本地服务**使用：脚本与 `models/` 一起打包到用户机器上运行，所有识别在本机完成，数据不出本地。

- **本机/局域网访问**：直接 `python ocr_service.py --host 0.0.0.0 --port 8000 --preload`，同网段设备通过 `http://<本机IP>:8000` 访问即可。
- **如需公网访问**：在网关(如 nginx)加 Basic 认证或 API Key,避免任意访问滥用。

---

## 十一、常见问题

**Q：同一台电脑能打开，另一台（局域网/公网）提示“服务离线”检查 127.0.0.1:8000？**
A：旧行为是把服务地址写死为 `127.0.0.1`。如用本页面请将「服务地址」留空，并 `Ctrl+F5` 强刷。

**Q：语音识别报“faster-whisper 未安装 / 模型下载失败”？**
A：确认装了 `faster-whisper`。正常情况下模型已随程序放在 `models/asr/faster-whisper-base/`，离线直接加载；只有该目录缺失时才会联网下载（此时可设 `HF_ENDPOINT=https://hf-mirror.com`）。

**Q：模型在哪里？换台电脑要不要重新下载？**
A：OCR 模型在 `models/ocr/*.onnx`，语音模型在 `models/asr/faster-whisper-base/`，合计约 171MB。把整个 `OCR/` 目录（含 `models/`）拷到新机器即可离线使用，无需联网下载。

**Q：想做成桌面软件装到用户本地，还需要请求远端服务吗？**
A：不需要。本项目本身就是「本地服务」：脚本 + `models/` 一起打包进安装包，用户机器上启动 `ocr_service.py`（或把 FastAPI 进程作为软件子进程拉起），所有识别都在本机完成，数据不出本地，也不依赖公网。

**Q：两个用户同时用，第二个会一直排队吗？**
A：不会。已修复 faster-whisper 默认串行的问题（`num_workers` 已按并发数设置），OCR/ASR/视频各有独立并发池，默认上限 6/3/3；超出上限才会排队。若机器核数少，可调小并发或调大 `OCR_CPU_THREADS`/`ASR_CPU_THREADS` 的单任务线程数。

**Q：音频/视频提示需要 ffmpeg？**
A：装 `imageio-ffmpeg`（自带 ffmpeg）或系统安装 ffmpeg 并加入 PATH。

**Q：拍照按钮没反应 / 无法调用相机？**
A：需要 HTTPS 或 localhost 环境（浏览器安全限制）；如需公网访问请自行加 HTTPS 反代；请用系统浏览器，微信/QQ 内嵌浏览器可能拦截相机。

**Q：视频识别文字为空？**
A：检查视频是否有音轨（无音轨走抽帧）；内容为纯图像时提供 `max_frames` 调大（≤8）；确认 ffmpeg 可解码该编码格式。

**Q：异步任务创建成功但一直 queued？**
A：任务队列有并发上限，前面的任务未完成时排队是正常现象；可在「异步」页等待或调大 `OCR_MAX_CONCURRENCY` 等。

**Q：批量上传多张图任务多会崩溃？**
A：不会——并发上限内运行，其余排队，进度条显示 `已完成 k/n`；如需加速调大并发（注意 CPU/内存）。

**Q：公网无鉴权安全吗？**
A：正式发布建议在网关(nginx / API Gateway)加 Basic 认证或 API Key，避免任意访问滥用。

---

## 十二、验证命令（一行看是否正常）

```bash
python tools/ocr_cli.py ../../../samples/sample_ad_1.png --pretty      # OCR 冒烟
curl http://127.0.0.1:8000/api/v1/health                     # 服务健康
curl -X POST http://127.0.0.1:8000/api/v1/asr -F "file=@../../../samples/test.mp3"  # 语音冒烟
curl -X POST http://127.0.0.1:8000/api/v1/video -F "file=@../../../samples/test.mp4" # 视频冒烟
python -m unittest tools.test_layout -v                      # 单元测试
python tools/stress_test.py --count 20 --workers 5           # 并发压测（需服务已启动）
```
