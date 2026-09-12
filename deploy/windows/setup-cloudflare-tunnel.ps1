param(
    [Parameter(Mandatory = $true)]
    [string]$TunnelToken,
    [string]$PublicUrl = "https://app.pauselab.dpdns.org"
)

$ErrorActionPreference = "Stop"
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "请以管理员身份运行 PowerShell。"
}

$cloudflared = Get-Command cloudflared.exe -ErrorAction SilentlyContinue
if (-not $cloudflared) {
    winget install --id Cloudflare.cloudflared --accept-package-agreements --accept-source-agreements
    $cloudflared = Get-Command cloudflared.exe -ErrorAction SilentlyContinue
}
if (-not $cloudflared) {
    throw "cloudflared 安装失败，请手工安装后重试。"
}

& $cloudflared.Source service install $TunnelToken
if ($LASTEXITCODE -ne 0) {
    throw "Cloudflare Tunnel 服务安装失败。"
}
Start-Service -Name "Cloudflared" -ErrorAction SilentlyContinue

Write-Host "Cloudflare Tunnel 服务已安装并启动。"
Write-Host "请在 Cloudflare Zero Trust 的 Tunnel Public Hostname 中确认："
Write-Host "  Hostname: app.pauselab.dpdns.org"
Write-Host "  Service:  http://127.0.0.1:8000"
Write-Host ""
Write-Host "公网健康检查: $PublicUrl/api/v1/health"
