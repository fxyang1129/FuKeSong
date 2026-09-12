# OCR_v2 — 多模态文字识别 + 广告风险检测(总览)

面向中老年保健消费场景的**本地化一站式广告识别系统**:用户上传一段文字 / 一张广告图 / 一段广告语音 / 一段广告视频,系统先识别出其中的文字,再判定是否为问题广告、给出风险等级、命中风险标签、并标出证据片段。

后端 FastAPI 启动后,手机或电脑浏览器打开 `http://127.0.0.1:8000` 即可使用(前端见 `web/`);也提供纯命令行、HTTP API、并发压测用法。所有识别与判定都在本机完成,**数据不出本地**。

---

## 一、目录与文档索引

```
D:\FuKeSong\                                       ← 仓库根
├── elder/                                          ← 老人端(此目录)
│   ├── README.md                                   ← 老人端整体 README:原理、流程、使用
│   ├── OCR_v2/                                     ← 识别层(本目录)
│   │   ├── OCR_v2/README_OCR.md                           ← OCR / ASR / Video 详细
│   │   ├── ocr_*.py / asr_*.py / video_*.py / media_utils.py
│   │   ├── ocr_service.py                          ← FastAPI 服务入口
│   │   ├── models/                                 ← 离线模型(随代码分发)
│   │   ├── tools/                                  ← CLI / 压测 / 客户端示例
│   │   └── web/                                    ← 前端页面
│   └── a1_extension/                               ← A1 广告风险检测
│       ├── README_A1.md
│       ├── backend/risk/                           ← 规则 + MacBERT + 融合
│       ├── api/                                    ← 命令行入口
│       ├── models/                                 ← MacBERT 权重(已随代码分发)
│       ├── training/  tests/  docs/  examples/
│       └── requirements.txt
├── family/                                         ← 家人端占位(暂未启用)
├── samples/                                        ← 测试图片/音频/视频(共享)
├── docs/                                           ← 路演 PPT / 合规声明等
└── elder.log / elder/OCR_v2/logs/                  ← 运行日志
```

> `web/upload.html / result.html / history.html / dashboard.html` 等是旧版前端,目前的根 `index.html` 是新版(适老化,大字版)。旧前端走 mock 数据,不依赖后端;新前端代码由后端 `/api/v1/*` 端点驱动。

---

## 二、系统架构(一句话 + 流程图)

```
              ┌──────────────────────────────────────────────────────────┐
              │                     输入                                  │
              │  文本聊天框  /  广告图  /  录音  /  视频                  │
              └───────────────┬──────────────────────────────────────────┘
                              │
                              ▼
   ┌─────────────────────────────────────────────────────────────────┐
   │  环节 1:多模态文字识别(详见 OCR_v2/README_OCR.md)                       │
   │  ┌──────────┐   ┌──────────┐   ┌───────────────────────────┐    │
   │  │ 图片 OCR │   │ 语音 ASR │   │ 视频: 抽音轨 ASR →         │    │
   │  │ (rapidocr│   │ (faster- │   │ 不够/低置信时抽帧 OCR     │    │
   │  │  PP-OCRv6│   │  whisper)│   │ (默认 ≤3 帧)             │    │
   │  │ +版面+   │   │  base    │   │                           │    │
   │  │ 艺术字)  │   │ int8 CPU │   │                           │    │
   │  └────┬─────┘   └────┬─────┘   └─────────┬─────────────────┘    │
   │       └───────────────┴─────────────────┘                      │
   │                       ↓ 输出统一 JSON:                          │
   │       {"type": "image|audio|video", "text": "..."}            │
   └────────────────────────┬────────────────────────────────────────┘
                            │ text
                            ▼
   ┌─────────────────────────────────────────────────────────────────┐
   │  环节 2:A1 广告风险检测(详见 README_A1.md)                      │
   │  ┌────────────────────┐    ┌───────────────────────────────┐    │
   │  │ 规则层(rules):      │ +  │ MacBERT 头微调               │    │
   │  │  - 绝对疗效承诺     │    │ (chinese-macbert-base        │    │
   │  │  - 将保健食品描述   │    │  + 任务头 A/B/D)             │    │
   │  │    为治病           │    │                              │    │
   │  │  - 诱导停药         │    │                              │    │
   │  │  - 假借背书         │    │                              │    │
   │  │  - 高压交易动作     │    │                              │    │
   │  │  - 利用恐慌         │    │                              │    │
   │  └─────────┬────────────┘    └──────────────┬───────────────┘    │
   │            └────────────┬───────────────────┘                    │
   │                         ↓ fusion(融合层)                        │
   │            warning context 检测(提醒/辟谣/反诈)→ 强制降级        │
   │            restricted safety fallback(完整营销语义)→ 升级 high  │
   │                         ↓                                      │
   │   { is_ad, risk_level, risk_tags, evidence_spans,              │
   │     abstain, needs_review, ... }                              │
   └─────────────────────────────────────────────────────────────────┘
```

**端到端串联**:`POST /api/v1/a1/classify` 一把搞定上传 → 识别 → 风险判定,内部按文件后缀自动分发。

---

## 三、核心环节原理

### 环节 1:多模态文字识别

| 输入 | 入口 | 引擎 | 关键参数 |
| --- | --- | --- | --- |
| 图片 (`.png/.jpg/...`) | `POST /api/v1/ocr` | `rapidocr` + PP-OCRv6(自带轻量 ONNX) | `enhance_mode=auto/always/never`、`min_confidence`、`max_image_side` |
| 音频 (`.mp3/.wav/...`) | `POST /api/v1/asr` | `faster-whisper` base(int8 CPU) | `lang=auto/zh/en`、`beam_size=1`、`vad_parameters.min_silence_ms=500` |
| 视频 (`.mp4/.mkv/...`) | `POST /api/v1/video` | 先抽音轨 ASR,不达标时抽帧 OCR | `max_frames`、`min_text_chars`、`VIDEO_ASR_CONF_THR` |

- **代码入口**:`ocr_core.py`(图片)、`asr_core.py`(音频)、`video_core.py`(视频),统一在 `ocr_service.py` 注册为 FastAPI 端点。
- **数据流**:上传文件 → 校验(扩展名/大小) → 队列限流(OCR/ASR/视频各自独立信号量) → 模型推理 → 统一 JSON。
- **并发**:OCR `OCR_MAX_CONCURRENCY=6`、ASR `ASR_MAX_CONCURRENCY=3`、视频 `VIDEO_MAX_CONCURRENT=3`,CPU 线程按 `核数 ÷ 并发数` 均分,避免抢资源。

### 环节 2:A1 广告风险检测

- **输入**:一段纯文本(从聊天框或环节 1 输出的 `text` 字段取)。
- **三层流水线**:
  1. **规则层**(确定性):12 条正则规则覆盖「绝对疗效 / 描述治病 / 制造恐慌 / 诱导停药 / 假借背书 / 高压交易」6 大风险类型。
  2. **MacBERT 头微调**:在 `hfl/chinese-macbert-base` 上冻结编码器,只训三个任务头(Task A 是否广告 / Task B 风险三档 / Task D 6 标签多标签)。
  3. **融合层**:`fuse_macbert_and_rules`——语义模型 + 规则锚定,带两道闸门:
     - `is_warning_or_quoted_ad_context`:命中「提醒/辟谣/反诈/引用广告」语境时**强制降级**(防误杀老人在群里转发的反诈提醒)。
     - `is_high_confidence_safety_fallback`:只有完整营销语义(疗效承诺 + 目标疾病 + 行动诱导,或停药 + 替代品)同时出现时**升级 high**。
- **代码入口**(默认在 `elder/OCR_v2/` 工作目录下):
  - 命令行:`python a1_extension/api/classify_text.py --text "..."`(纯规则)
  - 命令行:`python a1_extension/api/classify_macbert.py --models-dir a1_extension/models --text "..."`(MacBERT + 融合)
  - HTTP:通过 `POST /api/v1/a1/classify`(由环节 1 自动喂文本)或对外部 JSON 直接调 `a1_extension.backend.risk.adapter.classify_upstream_response_with_macbert`(在 `elder/a1_extension/` 下运行)。

### 环节 3:端到端串联

- **新加的端点**:`POST /api/v1/a1/classify`(同步)、`POST /api/v1/a1/classify/async`(异步)。
- **逻辑**:`_run_a1()` 按文件后缀分发到环节 1 的对应识别路径,拿到 `text` 后喂给环节 2 的 MacBERT pipeline,合并返回。
- **响应字段**:
  ```json
  {
    "code": 0,
    "message": "ok",
    "data": {
      "type": "image|audio|video",
      "text": "...识别出的文本...",
      "recognition": { /* 环节 1 的原始 JSON */ },
      "a1": {
        "is_ad": 0|1|null,
        "ad_score": 0.95,
        "risk_level": 0|1|2|null,
        "risk_tags": ["诱导停止或替换现有药物或治疗", ...],
        "evidence_spans": [{"text": "...", "risk_tag": "...", "start": 12, "end": 28, "rule_id": "..."}],
        "abstain": 0|1,
        "needs_review": false,
        "final_label": 0|1|2|3
      }
    }
  }
  ```

---

## 四、快速开始

### 1. 安装依赖

```powershell
# 主后端(识别层)
cd D:\FuKeSong\elder\OCR_v2
pip install -r requirements.txt

# A1 模块(MacBERT 依赖较重,可放独立目录避免污染主环境)
python -m pip install --target work\macbert_deps torch transformers scikit-learn
$env:A1_PYTHON_DEPS = "D:\FuKeSong\elder\OCR_v2\work\macbert_deps"
```

### 2. 启动服务

```powershell
# 仅 OCR/ASR/Video(没有 A1 也能跑,a1 端点返回 50310)
python ocr_service.py --preload

# 完整端到端(含 A1)
$env:A1_PYTHON_DEPS = "D:\FuKeSong\elder\OCR_v2\work\macbert_deps"
python ocr_service.py --preload
```

启动后浏览器访问 [http://127.0.0.1:8000](http://127.0.0.1:8000)。手机/局域网把 `127.0.0.1` 换成电脑 IP。

### 3. 三种调用方式

**方式 A:浏览器** — 打开首页,点按钮上传文件即可。

**方式 B:curl(仅 OCR)**

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ocr \
  -F "file=@../../samples/sample_ad_1.png"
```

**方式 C:端到端(A1 风险判定)**

```bash
curl -X POST http://127.0.0.1:8000/api/v1/a1/classify \
  -F "file=@../../samples/sample_ad_1.png"
```

**方式 D:纯命令行(A1 判定文本)**

```powershell
python ..\a1_extension\api\classify_macbert.py `
  --models-dir ..\a1_extension\models `
  --deps-path $env:A1_PYTHON_DEPS `
  --text "三天见效,可根治高血压,服用后不用再吃降压药" `
  --pretty
```

### 4. 验证服务正常

```powershell
# 健康检查
curl http://127.0.0.1:8000/api/v1/health
# {"code":0,"message":"ok","data":{"ok":true,"engine_loaded":true, ...}}

# OCR 单图冒烟
python tools\ocr_cli.py ..\..\..\samples\sample_ad_1.png --pretty

# 并发压测(需服务已启动)
python tools\stress_test.py --count 20 --workers 5
```

---

## 五、HTTP API 速查

| 端点 | 方法 | 用途 | 输入 | 关键输出 |
| --- | --- | --- | --- | --- |
| `/api/v1/health` | GET | 健康检查 | — | `engine_loaded/running/queued/done` |
| `/api/v1/info` | GET | 版本/配置/端点清单 | — | 端点列表、并发配置、模型路径 |
| `/api/v1/ocr` | POST | 同步图片 OCR | `file` + 可选 `params` | `text/blocks/stats` |
| `/api/v1/ocr/async` | POST | 异步图片 OCR | 同上 | `{job_id, poll_url}` |
| `/api/v1/asr` | POST | 同步语音转写 | `file` + `params.lang` | `text/segments/confidence` |
| `/api/v1/asr/async` | POST | 异步语音转写 | 同上 | `{job_id, poll_url}` |
| `/api/v1/video` | POST | 同步视频识别 | `file` + `params.max_frames` | `audio/frames/mode` |
| `/api/v1/video/async` | POST | 异步视频识别 | 同上 | `{job_id, poll_url}` |
| **`/api/v1/a1/classify`** | POST | **端到端识别 + 风险** | 图片/音频/视频 | `{type, text, recognition, a1}` |
| **`/api/v1/a1/classify/async`** | POST | 同上,异步 | 同上 | `{job_id, poll_url}` |
| `/api/v1/jobs/{job_id}` | GET | 任务状态轮询 | — | `{status, progress, stage, result}` |

详细字段含义 → `OCR_v2/README_OCR.md`(识别端点)和 `README_A1.md`(A1 输出协议)。

---

## 六、关键环境变量

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `OCR_MAX_CONCURRENCY` | 6 | 图片同时推理上限 |
| `ASR_MAX_CONCURRENCY` | 3 | 语音转写并发上限 |
| `VIDEO_MAX_CONCURRENT` | 3 | 视频任务并发 |
| `OCR_QUEUE_TIMEOUT` | 30 | 排队超时秒(超过返回 503) |
| `ASR_REPETITION_PENALTY` | 1.05 | faster-whisper 重复惩罚(原 1.2 已下调) |
| `ASR_MIN_SILENCE_MS` | 500 | VAD 静音阈值(原 400 已上调) |
| `ASR_COMPRESSION_RATIO_THR` | 2.4 | 压缩比阈值(过滤重复幻觉) |
| `ASR_LOG_PROB_THR` | -1.0 | 对数概率阈值(过滤低置信段) |
| `ASR_NO_SPEECH_THR` | 0.6 | 无语音概率阈值 |
| `ASR_TEMPERATURE` | 0.0 | 解码温度(0=确定性) |
| `A1_MODELS_DIR` | `a1_extension/models`(默认相对 `elder/`) | MacBERT 模型目录 |
| `A1_PYTHON_DEPS` | 未设 | 含 torch/transformers 的依赖目录 |
| `CORS_ORIGINS` | `*` | 跨域白名单(逗号分隔;`*` 时 credentials 自动关闭) |
| `MEDIA_MAX_MB` | 60 | 音视频上传上限 MB |
| `OCR_UPLOAD_MB` | 15 | 图片上传上限 MB |

---

## 七、部署模式

- **本机/局域网访问**:直接 `python ocr_service.py --host 0.0.0.0 --port 8000 --preload`,同网段设备通过 `http://<本机IP>:8000` 访问。
- **打包进桌面软件**:脚本 + `models/` 一起打包到用户机器上启动,识别在本机完成,数据不出本地,不需要远端服务。
- **如需公网访问**:在网关(nginx / API Gateway)加鉴权(Basic 认证或 API Key)。**不要直接开放到公网**——本项目未实现访问控制。

---

## 八、详细文档与下一步

- **OCR/ASR/Video 详细**:`OCR_v2/README_OCR.md`(目录结构、错误码、所有参数说明、并发模型、FAQ)
- **A1 广告风险检测详细**:`a1_extension/README_A1.md`(输出协议、规则定义、训练/评估报告入口、MacBERT 限制说明)
- **MacBERT 训练/迭代报告**(在 `elder/a1_extension/` 下):
  - `docs/macbert_training_report.md`
  - `docs/v2_iteration_report.md`
  - `docs/validation.md`

---

## 九、限制与已知问题(概要)

- MacBERT 编码器**冻结**,只训任务头;在 13 条 validation 上 Macro-F1 ≈ 0.42,与纯规则基线持平,**仍依赖规则层兜底**。
- Task D 多标签模型未达可用阈值,实际线上 risk_tags 主要由规则提供。
- 当前模型未在真实图片端到端测试(工程目录无可代表图片样本)。
- 视频抽帧 `-ss` 已改精确模式,但仍受 ffmpeg 解码速度限制。
- 前端 `web/index.html` 是新版(适老化),`web/upload.html / history.html / dashboard.html` 等是旧版(走 mock);新版前端的完整实现待开发。

需要哪部分更详细的展开,告诉我即可。
