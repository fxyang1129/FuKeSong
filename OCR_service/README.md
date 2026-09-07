# 广告图片 OCR 后端（ad_ocr.py）

基于 PaddleOCR 3.x + PPStructure（PP-StructureV3）的中英文广告图片文字识别服务。
支持复杂版面分析、艺术字/花体字二值化预处理、批量多线程并发、逐图错误隔离、
进度显示；结果统一输出 JSON，方便前端页面与后端接口直接消费。

- 依赖安装与 Python 版本要求：见 [requirements.md](requirements.md) 与 `requirements.txt`
- v1.1 新增：Windows 中文用户名自动规避、paddleocr 3.7 的 LayoutBlock 兼容等（见
  「易错问题排查」）

## 一、特性速览

1. **版面分析**：`structure` 模式走 PP-StructureV3，自动区分标题/正文/表格/图片
   等区域；`text` 模式退化为纯文字识别，速度更快。
2. **艺术字/花体字预处理**：`otsu` / `adaptive` / `fixed` 二值化；`auto` 模式在
   默认结果不佳时自动二值化重试并择优。
3. **批量并发**：多线程 + 每线程独立引擎（Paddle 推理线程安全），`--workers` 可控。
4. **健壮性**：单图失败不中断任务；错误进 JSON `errors` 字段；失败时打印完整
   traceback，便于定位。
5. **中文路径自动规避**：Windows 用户名含中文时自动迁移模型缓存到英文目录，
   防止 paddle 模型的 DLL 加载 / JSON 解析类报错。
6. **公网 / 手机访问**：配合 cpolar 隧道，可把 OCR 服务暴露到公网，手机不在同一
   WiFi 也能打开识别页面（详见「十、cpolar 公网访问」与 `PUBLIC_ACCESS.md`）。

## 二、环境准备（一次性）

```bash
# 1) 建议用 conda 建独立环境（Python 3.11，示例名为 fukesong）
conda create -n fukesong python=3.11 -y
conda activate fukesong

# 2) 安装依赖（国内可加清华镜像 -i .../simple）
cd OCR_service(cd到当前文件夹路径)
pip install -r requirements.txt

# 3) Windows 用户名含中文的机器，务必建议固化模型缓存目录（见“易错问题 #1”）
setx PADDLE_PDX_CACHE_HOME "D:\paddle_model_cache"
```

安装后自检：

```bash
python -c "import paddle, paddleocr; print(paddle.__version__, paddleocr.__version__)"
python -c "from paddleocr import PPStructureV3; print('PPStructureV3 OK')"
```

## 三、以 test1.jpg 为例的完整运行流程

```cmd
# 0) 进入项目目录并激活环境
cd /d D:\FuKeSong\OCR_service
conda activate fukesong

# 1) 单图 + 版面分析（推荐，输出结构化 JSON）
python ad_ocr.py -i test1.jpg -o test1.json
# 预期结果（已实测）：
#   OCR: 100%|██| 1.00/1.00
#   完成：成功 1/1，失败 0，总耗时 ...
#   结果已写入: D:\FuKeSong\test1.json

# 2) 只看文字、不做版面分析（更快，适合纯文字广告）
python ad_ocr.py -i test1.jpg -o test1_text.json --mode text

# 3) 查看输出（Windows PowerShell）
Get-Content test1.json -Encoding utf8
# 或（Python 打印美观版）
python -c "import json;print(json.dumps(json.load(open('test1.json',encoding='utf-8')),ensure_ascii=False,indent=2))"
```

第一条运行会触发模型下载（约几分钟），之后各模式秒级复用已缓存模型。
首次加载 PP-StructureV3 全套模型约 1~2 分钟属正常。

读取结果字段（前端可用）：
- `results[0].text`：整图全文（块间换行）
- `results[0].blocks[]`：版面块数组，字段 `type`、`bbox[x1,y1,x2,y2]`、`text`、`confidence`
- `results[0].blocks[].type` 常见值：`doc_title` / `text` / `table` / `figure` 等
- `batch` 顶层：`total / succeeded / failed / errors[] / elapsed_ms`

## 四、常用命令与参数

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `-i, --input` | 必填 | 图片文件或文件夹（递归） |
| `-o, --output` | `ocr_result.json` | 结果 JSON 路径 |
| `--mode` | `structure` | `structure`=版面分析；`text`=纯文字 |
| `--preprocess` | `auto` | `none` / `otsu` / `adaptive` / `fixed` / `auto` |
| `--lang` | `ch` | `ch`=中文+英文 |
| `--device` | `cpu` | `cpu` / `cuda`（GPU 需省 `paddlepaddle-gpu`） |
| `--workers` | 自动 | structure 默认 1；text 默认 ≤4 |
| `--min-confidence` | `0` | 过滤低置信度行 |
| `--no-sort` / `--no-recursive` / `--no-progress` / `-v` | - | 见 `--help` |

批量示例：

```bash
python ad_ocr.py -i ./ads/ -o out/result.json           # 递归扫描 ads/ 下全部图片
python ad_ocr.py -i ./ads/ -o out/result.json --workers 2 --mode text
```

## 五、后端 / 前端集成（FastAPI 示例）

```python
from fastapi import FastAPI, UploadFile
import numpy as np, cv2
from ad_ocr import AdOcrService, OcrConfig

app = FastAPI()
svc = AdOcrService()                     # 等价 OcrConfig(mode="structure", preprocess="auto")

@app.post("/ocr")
async def ocr(file: UploadFile):
    data = np.frombuffer(await file.read(), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)     # 前端上传 -> numpy BGR
    return svc.recognize_image(img, file.filename)  # -> dict，可直接 JSON 返回

@app.post("/ocr/batch")
async def ocr_batch(files: list[str]):
    # 前端传上磁盘路径列表（后端服务与磁盘同机）时
    return svc.recognize_batch(files)
```

进程常驻时建议 `--workers 1` + 每请求复用同一 `AdOcrService`（引擎只初始化一次）。

## 六、输出 JSON 结构（单条）

```json
{
  "generator": "ad_ocr.py v1.1",
  "config": { "mode": "structure", "preprocess": "auto", "device": "cpu", "workers": 1 },
  "total": 1, "succeeded": 1, "failed": 0,
  "results": [
    {
      "file": "D:/FuKeSong/test1.jpg", "name": "test1.jpg", "success": true,
      "width": 418, "height": 314,
      "engine": "PP-StructureV3", "mode": "structure", "preprocess": "original",
      "blocks": [
        { "type": "doc_title", "bbox": [35.0, 48.0, 278.0, 75.0],
          "text": "健力多旗舰氨糖2832", "confidence": null }
      ],
      "text": "健力多旗舰氨糖2832\n...",
      "line_count": 5, "mean_confidence": 0.0,
      "elapsed_ms": 108658
    }
  ],
  "errors": []
}
```

`confidence`：LayoutBlock 类块无逐块置信度时为 `null`；文本类引擎（`text` 模式）
各行为真实置信度。

## 七、易错问题排查（重要）

| # | 现象 | 原因 | 解决 |
| --- | --- | --- | --- |
| 1 | `DLL load failed while importing libpaddle: 拒绝访问` 或 `[json.exception.parse_error.101] ... 空输入`，或模型目录读不到 | **Windows 用户名/路径含中文**，paddle 在非 ASCII 路径下加载失败 | 设置 `PADDLE_PDX_CACHE_HOME=D:\paddle_model_cache`（脚本 v1.1 已自动规避；可再 `setx` 固化） |
| 2 | `A dependency error occurred during pipeline creation`（PPStructureV3 初始化失败） | 缺少 paddlex 的 OCR 附加依赖 | `pip install "paddlex[ocr]==3.7.2"`（见 `requirements.txt`） |
| 3 | `ValueError: not enough values to unpack (expected 3, got 2)` | 旧版脚本把单通道二值图送入 PPStructure，内部 `h,w,c=img.shape` 解包失败 | 升级至 v1.1（`grap2bgr` 转换已内置） |
| 4 | 识别成功但 `blocks` 为空 | paddleocr 3.7 返回 `LayoutBlock` 对象而非 dict，旧解析器丢弃 | v1.1 已兼容；确认用的是本项目 `ad_ocr.py` |
| 5 | 模型下载慢 / 卡在“Checking connectivity to the model hosters” | 网络到模型源不稳定 | 重跑即可续传；可设 `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True` 跳过检测 |
| 6 | structure 模式启动慢、内存高 | PP-StructureV3 每次初始化十几套模型，每线程一套 | 保持 `--workers 1`（默认已如此）；无需并发时用 `text` 模式 |
| 7 | 遇到过 `DLL load failed while importing libpaddle: 拒绝访问` 出现在 ctypes 测试中但重启后恢复 | 偶发系统级文件占用/临时扫描 | 重启电脑后重试 `import paddle` |
| 8 | 编译警告 `No ccache found` / `oneDNN v3.6.2` 日志 | 正常提示，非错误 | 忽略即可 |
| 9 | 中文图片文件名识别失败 | 老版本用 `cv2.imread` 不支持非 ASCII 路径 | v1.1 用字节流读取（已内置），无需改名 |

## 八、性能建议（批量大文件夹）

- `text` 模式速度最快；`structure` 模式每张图约在 10 ~ 35s（CPU，视图复杂）。
- CPU 批量：`--workers 4`（text）/ `--workers 1`（structure）。
- GPU：`--device cuda` 并安装 `paddlepaddle-gpu`，显著提速。
- 首次启动加载模型占大头，尽力保活服务进程（前端后端集成场景请复用 `AdOcrService`）。

## 九、网页版服务（手机 / 电脑浏览器访问）

方案 A 落地：`ad_ocr.py` 已包成 FastAPI 服务，并附一个手机/电脑双端自适应前端页面。

### 9.1 启动

```bash
# 安装 Web 依赖（requirements.txt 已含）
pip install -r requirements.txt

# 启动（结构模式，精度优先）
python api_server.py

# 轻量模式（速度/内存更低，适合手机端随手识别）
python api_server.py --mode text --model-level mobile --host 0.0.0.0 --port 8000

# Windows 一键启动（双击）
run_server.bat
```

### 9.2 访问

| 端 | 地址 |
| --- | --- |
| 电脑本机 | http://127.0.0.1:8080 |
| 手机（同一 WiFi） | http://<电脑局域网IP>:8080 （如 http://192.168.1.5:8080） |
| 接口文档(Swagger) | http://<地址>:8080/docs |

> 手机访问需防火墙放行 8080 端口；Windows 首次会弹“允许访问网络”，点允许即可。

### 9.3 API

- `POST /ocr`：`multipart/form-data` 上传字段 `file`，可附带**识别参数**（下方表格），
  返回识别 JSON（含 `md5`、`cached`、本次使用的 `mode/model_level/lang/preprocess` 等）。
- `GET /config`：服务默认识别参数与可选值，前端下拉框据此初始化。
- `GET /health`：服务与引擎状态、缓存条目数、引擎池占用。
- `GET /`：前端网页。

`POST /ocr` 可选参数（与 CLI `ad_ocr.py` 参数一一对应，未传时使用启动默认值）：

| 表单字段 | 可选值 | 默认 | 说明 |
| --- | --- | --- | --- |
| `mode` | `structure` / `text` | 启动默认 | structure=版面分析（复杂排版）；text=纯文本（快） |
| `preprocess` | `auto` / `none` / `otsu` / `adaptive` / `fixed` | 启动默认 | 艺术字/花体字二值化增强 |
| `model_level` | `server` / `mobile` | 启动默认 | mobile=PP-OCRv5 轻量模型 |
| `lang` | `ch` / `en` / `chinese_cht` / `japan` / `korean` / `latin` | 启动默认 | 识别语言 |
| `min_confidence` | 0~1 小数 | `0` | 低于该值的文本行被过滤 |
| `sort` | `0` / `1` | `1` | 是否按阅读顺序排序输出 |

> `mode / model_level / lang` 决定模型加载，服务端用“引擎池”复用（默认最多 3 套），
> 切换后首次请求稍慢（加载对应模型），之后复用；`preprocess / min_confidence / sort`
> 为轻量参数，逐请求生效、不重新加载模型。

curl 示例：

```bash
curl -X POST -F "file=@test1.jpg" -F "mode=structure" -F "preprocess=adaptive" \
     -F "model_level=server" http://127.0.0.1:8080/ocr
```

### 9.4 服务参数

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--mode` | `structure` | 结构模式 / `text` 纯文字 |
| `--model-level` | `server` | `mobile` 用 PP-OCRv5 轻量模型（内存/耗时约一半） |
| `--preprocess` | `auto` | `otsu/adaptive/fixed` 二值化增强（艺术字/花体字） |
| `--lang` | `ch` | 识别语言（可在网页按图切换） |
| `--min-confidence` | `0` | 置信度过滤阈值 |
| `--host` | `0.0.0.0` | 监听地址 |
| `--port` | `8000` | 端口 |
| `--max-upload-mb` | `10` | 上传大小上限 |
| `--cache-dir` / `--no-cache` | `cache/` | 结果缓存目录 / 关闭缓存 |

> 以上参数均可作为网页前端“识别参数”卡片，按图临时切换而无需重启服务。

### 9.5 部署要点（避免卡死）

- 服务常驻一个进程，引擎全局复用（首次请求才加载，之后复用）
- 手机端只上传/收 JSON，不做任何计算
- 广告图建议 ≤2000px；超大图先压缩再传
- 并发请求排队（单引擎串行）；人多时用 `--mode text` + `--model-level mobile`
  ；正式环境按需扩容或 GPU（`--device cuda`）


## 十、cpolar 公网访问（手机任意网络使用）

把 OCR 服务通过 cpolar 穿透到公网，手机不连接同一 WiFi（如 4G/5G/别家网络）也能使用。
完整图文步骤见 **`PUBLIC_ACCESS.md`**，这里给最快操作：

```bash
# 1) 启动 OCR 服务在 8080（cpolar 隧道指向的端口），或双击 run_server.bat
set PADDLE_PDX_CACHE_HOME=D:\paddle_model_cache
python api_server.py --mode text --model-level mobile --port 8080

# 2) cpolar 隧道默认开机自启；若手动，用管理员命令：
net start cpolar

# 3) 查看公网地址：cpolar 本地面板 http://127.0.0.1:9200 ，
#    或登录 https://dashboard.cpolar.com 隧道管理，复制形如 https://xxxxx.r23.cpolar.top 的地址
```

拿到公网地址后，手机 / 任何设备浏览器打开即可：

```
https://xxxxx.r23.cpolar.top
```

自检：浏览器访问 `https://xxxxx.r23.cpolar.top/health`，返回 `{"status":"ok",...}` 即链路正常。

当前公网地址为：`https://389a7748.r23.cpolar.top/`

> 注意：公网暴露有一定安全风险（任何人都能上传图片），仅临时用在沙即可；免费随机域名
> 每次重启可能变化，重连后需重新取地址。详细排错见 `PUBLIC_ACCESS.md`。
