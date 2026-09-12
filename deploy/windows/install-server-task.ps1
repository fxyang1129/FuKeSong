param(
    [string]$PythonPath = "E:\Anaconda\envs\fukesong\python.exe",
    [string]$ServerRoot = "D:\FuKeSong\elder\OCR_v2",
    [string]$DataRoot = "D:\FuKeSong\elder\OCR_v2",
    [string]$PublicUrl = "https://app.pauselab.dpdns.org",
    [string]$TaskName = "PauseLab Server"
)

$ErrorActionPreference = "Stop"
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "请以管理员身份运行 PowerShell。"
}

$startScript = Join-Path $PSScriptRoot "start-public-server.ps1"
$arguments = @(
    "-NoProfile",
    "-ExecutionPolicy", "Bypass",
    "-File", "`"$startScript`"",
    "-PythonPath", "`"$PythonPath`"",
    "-ServerRoot", "`"$ServerRoot`"",
    "-DataRoot", "`"$DataRoot`"",
    "-PublicUrl", "`"$PublicUrl`""
) -join " "

$action = New-ScheduledTaskAction `
    -Execute "powershell.exe" `
    -Argument $arguments `
    -WorkingDirectory $ServerRoot
$trigger = New-ScheduledTaskTrigger -AtStartup
$taskPrincipal = New-ScheduledTaskPrincipal `
    -UserId "SYSTEM" `
    -LogonType ServiceAccount `
    -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Days 0)

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $taskPrincipal `
    -Settings $settings `
    -Force | Out-Null

Start-ScheduledTask -TaskName $TaskName
Write-Host "已注册并启动计划任务: $TaskName"
Write-Host "公网地址: $PublicUrl"
