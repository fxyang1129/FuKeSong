@echo off
rem ============================================================
rem  ad_ocr.py 一键运行（含中文路径规避）
rem  用法: run_ocr.bat -i 图片 -o 结果.json
rem        run_ocr.bat -i 图片文件夹 --workers 4
rem ============================================================
cd /d "%~dp0"

if "%PADDLE_PDX_CACHE_HOME%"=="" set "PADDLE_PDX_CACHE_HOME=D:\paddle_model_cache"

where python >nul 2>nul
if errorlevel 1 (
  echo [错误] 未找到 python，请先 conda activate fukesong 再运行。
  pause & exit /b 1
)

python ad_ocr.py %*
