# 环境依赖说明（requirements.md）

广告图片 OCR 后端（`ad_ocr.py`）所需的全部依赖与安装方式。
正式的 pip 依赖清单见同目录 `requirements.txt`。

## 一、运行环境要求

| 项目 | 要求 |
| --- | --- |
| Python | 3.9 ~ 3.12（推荐 3.11；3.13+ 会因 paddle 不支持而报错） |
| 操作系统 | Windows 10/11、Linux、macOS 均可（本教程以 Windows 为例） |
| 磁盘空间 | 安装包约 2 GB，模型缓存约 2~4 GB |
| 网络 | 首次运行需联网下载模型（自动，支持断点续传） |

## 二、依赖一览

| 依赖包 | 用途 | 必装 |
| --- | --- | --- |
| `paddlepaddle>=3.0.0` | Paddle 推理框架（CPU） | ✅ |
| `paddleocr>=3.0.0` | OCR / PP-StructureV3 版面分析 | ✅ |
| `paddlex[ocr]>=3.7.0` | 版面管线附加依赖（**缺了会直接报错**） | ✅ |
| `opencv-python>=4.8.1` | 图像读取、二值化预处理 | ✅ |
| `numpy>=1.24.0` | 图像数组运算 | ✅ |
| `Pillow>=10.0.0` | 图像辅助 | ✅ |
| `tqdm>=4.66.0` | 批量进度条（可选，缺省自动降级） | ⬜ |

## 三、安装命令

```bash
cd OCR_service

# 1) CPU 机器
pip install -r requirements.txt

# 2) 国内网络慢时加清华镜像
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 3) NVIDIA GPU 机器（替换 paddlepaddle）
pip install paddlepaddle-gpu==3.3.1 paddleocr==3.7.2 "paddlex[ocr]==3.7.2"
```

> 注意：`pip install paddlex[ocr]` 会多装 lxml、scipy、scikit-learn、
> sentencepiece、tokenizers 等包（PP-StructureV3 三线用），体积约几百 MB，
> 属正常现象。

## 四、Windows 中文用户名（本项目已自动规避）

若你的 Windows 用户名/路径含中文（如 `C:\Users\杨馨贻`），paddle 的
模型下载与加载会失败（表现为 DLL 加载失败 / JSON 解析空输入 / 模型目录读不到）。
解决办法是把模型缓存指到纯英文目录：

```cmd
# 建议用 setx 永久写入（重启终端生效）
setx PADDLE_PDX_CACHE_HOME "D:\paddle_model_cache"

# 或仅当前终端临时生效
set PADDLE_PDX_CACHE_HOME=D:\paddle_model_cache
```

`ad_ocr.py` 已内置自动规避：检测到非 ASCII 的 Windows 主目录时，
会自动把 `PADDLE_PDX_CACHE_HOME` 指到 `D:/paddle_model_cache`
（不存在则回退 `C:/Users/Public/paddle_model_cache`），无需手动干预。

## 五、模型下载（首次运行）

- 首次运行会按需下载 PP-StructureV3 全套模型（版面、OCR、表格、公式、
  印章等十余个），自动缓存到 `PADDLE_PDX_CACHE_HOME`，之后秒级复用。
- 模型源自动海外/国内回退（aistudio 404 时自动切 modelscope）。
- 下载中断后重跑即可续传；如需强制重下，删除对应模型目录
  （如 `D:\paddle_model_cache\official_models\PP-DocBlockLayout`）。

## 六、安装后自检

```bash
python -c "import paddle, paddleocr; print(paddle.__version__, paddleocr.__version__)"
python -c "from paddleocr import PPStructureV3; print('PPStructureV3 OK')"
```

两条都无报错即环境就绪。第一条若中文用户名报错，参考上面第四节。


## 七、网页版 API / 手机访问（可选）

把识别能力变成网页服务（`api_server.py`），手机/电脑浏览器直接可传图识别：

```bash
pip install fastapi uvicorn python-multipart
python api_server.py --mode text --model-level mobile --host 0.0.0.0 --port 8080
# 电脑本机打开:  http://127.0.0.1:8080
# 手机(同一WiFi)打开: http://<电脑局域网IP>:8080
```

- 后端只加载一套引擎（引擎在首次请求时初始化，首张图会慢 1~3 分钟属正常）
- 图片按 MD5 缓存结果，重复图片秒回（默认缓存目录 `cache/`）
- 接口文档（Swagger）：`http://<地址>:8000/docs`


## 八、cpolar 公网穿透（手机任意网络访问，可选）

不依赖 pip 的 Python 包，是独立的桌面工具 + 账号服务，用来把本地 OCR 服务暴露到公网，
让手机不在同一 WiFi 也能访问识别页面。详细完整步骤见同目录 `PUBLIC_ACCESS.md`。

- 主程序：cpolar 客户端（Windows 版），下载 <https://www.cpolar.com/download>
- 账号：免费注册，个人中心获取 `authtoken`
- 隧道配置存于 `C:\Users\<用户名>\.cpolar\cpolar.yml`
- 本项目 OCR 服务端口固定用 `8080`，对应 cpolar 里建的 http 隧道（本机地址 `localhost:8080`）

要点：
1. 先建好到 `8080` 的隧道（如 `fukesong`），`start_type: enable`
2. 启动 OCR 服务在 8080（`python api_server.py --port 8080`）
3. 浏览器打开 cpolar 面板 `http://127.0.0.1:9200` 查看公网地址
4. 手机任意网络访问 `https://xxxxx.r23.cpolar.top` 即可使用

cpolar 客户端不在本仓库 requirements 内（是独立工具），已安装时无需额外 pip 包。
