param(
    [string]$PythonPath = "E:\Anaconda\envs\fukesong\python.exe",
    [string]$ServerRoot = "D:\FuKeSong\elder\OCR_v2",
    [string]$DataRoot = "D:\FuKeSong\elder\OCR_v2",
    [string]$PublicUrl = "https://app.pauselab.dpdns.org",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Path $DataRoot -Force | Out-Null
New-Item -ItemType Directory -Path (Join-Path $DataRoot "media_store") -Force | Out-Null

try {
    $health = Invoke-RestMethod "http://127.0.0.1:$Port/api/v1/health" -TimeoutSec 3
    if ($health.code -eq 0) {
        Write-Host "PauseLab server is already running."
        exit 0
    }
} catch {
    # The server is not running yet.
}

$env:USER_DATA_FILE = Join-Path $DataRoot ".user_data.json"
$env:MEDIA_STORE_DIR = Join-Path $DataRoot "media_store"
$env:CORS_ORIGINS = "$PublicUrl,http://127.0.0.1:18765,http://127.0.0.1:18766"
$env:WORKERS = "1"
$env:PROXY_HEADERS = "1"
$env:FORWARDED_ALLOW_IPS = "127.0.0.1"

Set-Location -LiteralPath $ServerRoot
$logFile = Join-Path $DataRoot "logs\server.log"
New-Item -ItemType Directory -Path (Split-Path -Parent $logFile) -Force | Out-Null
& $PythonPath "ocr_service.py" `
    --host 127.0.0.1 `
    --port $Port `
    --preload `
    --proxy-headers `
    --forwarded-allow-ips 127.0.0.1 *>> $logFile
