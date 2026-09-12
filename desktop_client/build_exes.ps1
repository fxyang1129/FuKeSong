param(
    [string]$ServerUrl = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = "E:\Anaconda\envs\fukesong\python.exe"

if (-not (Test-Path -LiteralPath $Python)) {
    throw "找不到 fukesong Python: $Python"
}

Push-Location $Root
try {
    & $Python "$PSScriptRoot\make_icons.py"
    $buildConfig = Join-Path $PSScriptRoot ".build_config.json"
    @{ server_url = $ServerUrl.Trim().TrimEnd("/") } |
        ConvertTo-Json |
        Set-Content -LiteralPath $buildConfig -Encoding UTF8

    $CommonArgs = @(
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        "--distpath", (Join-Path $Root "dist"),
        "--workpath", (Join-Path $Root "build\pyinstaller"),
        "--specpath", (Join-Path $Root "build\specs"),
        "--add-data", "$Root\elder\web-app;web\elder",
        "--add-data", "$Root\family\web-app;web\family",
        "--add-data", "$Root\web-common;web\web-common",
        "--add-data", "$buildConfig;.",
        "$PSScriptRoot\launcher.py"
    )

    & $Python -m PyInstaller @CommonArgs `
        --name "PauseLab-Elder" `
        --icon "$PSScriptRoot\generated\elder.ico"
    if ($LASTEXITCODE -ne 0) { throw "老人端 EXE 构建失败" }

    & $Python -m PyInstaller @CommonArgs `
        --name "PauseLab-Family" `
        --icon "$PSScriptRoot\generated\family.ico"
    if ($LASTEXITCODE -ne 0) { throw "家人端 EXE 构建失败" }

    Write-Host ""
    Write-Host "构建完成:"
    Write-Host "  $(Join-Path $Root 'dist\PauseLab-Elder.exe')"
    Write-Host "  $(Join-Path $Root 'dist\PauseLab-Family.exe')"
}
finally {
    Pop-Location
}
