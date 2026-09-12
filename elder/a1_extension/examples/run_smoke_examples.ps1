$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
# 路径不再硬编码,优先用环境变量;否则给清晰报错。
$Py = $env:A1_PYTHON_BIN
if (-not $Py) { $Py = "python" }   # 退回到 PATH 上的 python(环境装好 torch/transformers 时可用)
$env:A1_PYTHON_DEPS = $env:A1_PYTHON_DEPS
if (-not $env:A1_PYTHON_DEPS) {
    Write-Error "未设置 A1_PYTHON_DEPS(指向含 torch/transformers 的依赖目录)。如已 pip install 到当前 python,可设为空字符串。"
}
$env:PYTHONPATH = $Root
$Models = Join-Path $Root "models"
$Api = Join-Path $Root "api\classify_ocr_payload_macbert.py"
$Examples = Join-Path $Root "examples"

Write-Host "`n[1] ordinary chat payload"
& $Py $Api --models-dir $Models --deps-path $env:A1_PYTHON_DEPS --input-json (Join-Path $Examples "ocr_payload_ordinary_chat.json") --pretty

Write-Host "`n[2] high-risk advertisement payload"
& $Py $Api --models-dir $Models --deps-path $env:A1_PYTHON_DEPS --input-json (Join-Path $Examples "ocr_payload_high_risk.json") --pretty

Write-Host "`n[3] warning / quoted-ad context payload"
& $Py $Api --models-dir $Models --deps-path $env:A1_PYTHON_DEPS --input-json (Join-Path $Examples "ocr_payload_warning_context.json") --pretty

Write-Host "`nDone."
