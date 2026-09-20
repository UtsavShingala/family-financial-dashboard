# No-admin alternative to install_task.ps1: drops a launcher into the current user's Startup folder
# so the collector scheduler starts (hidden) at every logon, and starts it now.
# Run from a normal PowerShell:  .\scripts\install_startup.ps1
# Remove with:  Remove-Item "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\FinancialDashboardScheduler.vbs"

$repo = Split-Path -Parent $PSScriptRoot
$uv = (Get-Command uv).Source
$logDir = Join-Path $repo "data\logs"
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir "scheduler.log"

$cmd = Join-Path $repo "scripts\run_scheduler.cmd"
@"
@echo off
cd /d "$repo"
"$uv" run financial-dashboard scheduler >> "$log" 2>&1
"@ | Set-Content -Path $cmd -Encoding ASCII

# .vbs so no console window appears at logon
$startup = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"
$vbs = Join-Path $startup "FinancialDashboardScheduler.vbs"
@"
Set sh = CreateObject("WScript.Shell")
sh.Run """$cmd""", 0, False
"@ | Set-Content -Path $vbs -Encoding ASCII

# start it now, detached from this shell
Start-Process -FilePath "wscript.exe" -ArgumentList "`"$vbs`"" -WindowStyle Hidden
Write-Output "startup launcher: $vbs"
Write-Output "log: $log"
