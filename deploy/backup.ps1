param(
    [string]$DataRoot = "D:\FuKeSong\elder\OCR_v2",
    [string]$BackupRoot = "D:\PauseLabBackups"
)

$ErrorActionPreference = "Stop"
$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$target = Join-Path $BackupRoot $timestamp
New-Item -ItemType Directory -Path $target -Force | Out-Null

$userData = Join-Path $DataRoot ".user_data.json"
$mediaData = Join-Path $DataRoot "media_store"

if (Test-Path -LiteralPath $userData) {
    Copy-Item -LiteralPath $userData -Destination (Join-Path $target ".user_data.json")
}
if (Test-Path -LiteralPath $mediaData) {
    Copy-Item -LiteralPath $mediaData -Destination (Join-Path $target "media_store") -Recurse
}

Write-Host "备份完成: $target"
