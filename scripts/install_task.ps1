# Registers a Windows Task Scheduler task that starts the collector scheduler at logon and keeps it running.
# Run once from an elevated PowerShell:  .\scripts\install_task.ps1
# Remove with:  Unregister-ScheduledTask -TaskName "FinancialDashboardScheduler" -Confirm:$false

$repo = Split-Path -Parent $PSScriptRoot
$uv = (Get-Command uv).Source
$logDir = Join-Path $repo "data\logs"
New-Item -ItemType Directory -Force $logDir | Out-Null

$action = New-ScheduledTaskAction -Execute "powershell.exe" `
  -Argument "-NoProfile -WindowStyle Hidden -Command `"& '$uv' run financial-dashboard scheduler *>> '$logDir\scheduler.log'`"" `
  -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 2) `
  -ExecutionTimeLimit (New-TimeSpan -Days 365) -StartWhenAvailable -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "FinancialDashboardScheduler" -Action $action -Trigger $trigger -Settings $settings `
  -Description "Family Financial Dashboard collectors (BSE/NSE/AMFI/RSS)" -Force | Out-Null
Start-ScheduledTask -TaskName "FinancialDashboardScheduler"
Write-Output "registered and started FinancialDashboardScheduler; log: $logDir\scheduler.log"
