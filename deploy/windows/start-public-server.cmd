@echo off
setlocal
set "PYTHON_PATH=E:\Anaconda\envs\fukesong\python.exe"
set "SERVER_ROOT=D:\FuKeSong\elder\OCR_v2"
set "DATA_ROOT=D:\FuKeSong\elder\OCR_v2"
set "PUBLIC_URL=https://app.pauselab.dpdns.org"
set "USER_DATA_FILE=%DATA_ROOT%\.user_data.json"
set "MEDIA_STORE_DIR=%DATA_ROOT%\media_store"
set "CORS_ORIGINS=%PUBLIC_URL%,http://127.0.0.1:18765,http://127.0.0.1:18766"
set "WORKERS=1"
set "PROXY_HEADERS=1"
set "FORWARDED_ALLOW_IPS=127.0.0.1"

if not exist "%DATA_ROOT%\logs" mkdir "%DATA_ROOT%\logs"
cd /d "%SERVER_ROOT%"
"%PYTHON_PATH%" ocr_service.py --host 127.0.0.1 --port 8000 --preload --proxy-headers --forwarded-allow-ips 127.0.0.1 >> "%DATA_ROOT%\logs\server.log" 2>&1
