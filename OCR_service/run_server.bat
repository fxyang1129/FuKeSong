@echo off
rem ============================================================
rem  ad_ocr 网页服务一键启动（配合 cpolar 公网穿透）
rem  本地地址: http://127.0.0.1:8080
rem  公网地址: 见 cpolar 日志/面板, 形如 https://xxxx.r23.cpolar.top
rem  手机(任何网络): 浏览器打开公网地址即可使用
rem ============================================================
cd /d "%~dp0"
set "PADDLE_PDX_CACHE_HOME=D:\paddle_model_cache"

echo 正在启动 OCR 网页服务(端口 8080)...
echo 请勿关闭此窗口; 首次识别会加载模型需 1~3 分钟
"E:\Anaconda\envs\fukesong\python.exe" api_server.py --mode text --model-level mobile --port 8080
