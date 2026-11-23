# No-admin auto-start: drops one launcher into the current user's Startup folder that starts, hidden,
# at every logon:
#   - the collector scheduler           (scripts\run_scheduler.cmd, log data\logs\scheduler.log)
#   - the API on 127.0.0.1:8210         (scripts\run_api.cmd,       log data\logs\api.log)
#   - the website on port 3210          (scripts\run_web.cmd,       log data\logs\web.log)
# The API and website launchers are watchdogs: every 10 s they check the port and start the server
# again if nothing is listening, so a crash heals itself and a second copy is never started.
# The website runs in production mode only after scripts\rebuild_site.ps1 has built it (it writes
# web\.next\PROD_READY); until then, or if a build fails, it runs the dev server.
#
# Run from a normal PowerShell:  .\scripts\install_startup.ps1   (safe to run again)
# Remove with:  Remove-Item "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\FinancialDashboard*.vbs"

$repo = Split-Path -Parent $PSScriptRoot
$uv = (Get-Command uv).Source
$npm = (Get-Command npm.cmd).Source
$logDir = Join-Path $repo "data\logs"
New-Item -ItemType Directory -Force $logDir | Out-Null

# All three use --no-sync. They start together at logon, and whichever runs first holds
# financial-dashboard.exe, so a sync in any of the others would fail trying to replace it and that
# process would never start. After changing dependencies, run `uv sync` by hand with them stopped.
@"
@echo off
cd /d "$repo"
"$uv" run --no-sync financial-dashboard scheduler >> "$logDir\scheduler.log" 2>&1
"@ | Set-Content -Path (Join-Path $repo "scripts\run_scheduler.cmd") -Encoding ASCII

@"
@echo off
rem Watchdog for the API: start it when nothing listens on 8210, check again every 10 s.
cd /d "$repo"
:loop
netstat -ano | findstr /r /c:":8210 .*LISTENING" >nul
if errorlevel 1 "$uv" run --no-sync financial-dashboard serve >> "$logDir\api.log" 2>&1
timeout /t 10 /nobreak >nul
goto loop
"@ | Set-Content -Path (Join-Path $repo "scripts\run_api.cmd") -Encoding ASCII

@"
@echo off
rem Watchdog for the website: production build if rebuild_site.ps1 made one, else the dev server.
cd /d "$repo\web"
:loop
netstat -ano | findstr /r /c:":3210 .*LISTENING" >nul
if not errorlevel 1 goto wait
if exist ".next\PROD_READY" (
  call "$npm" run start >> "$logDir\web.log" 2>&1
) else (
  call "$npm" run dev >> "$logDir\web.log" 2>&1
)
:wait
timeout /t 10 /nobreak >nul
goto loop
"@ | Set-Content -Path (Join-Path $repo "scripts\run_web.cmd") -Encoding ASCII

# .vbs so no console window appears at logon; 0 = hidden, False = do not wait
$startup = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"
$old = Join-Path $startup "FinancialDashboardScheduler.vbs"
if (Test-Path $old) { Remove-Item $old }  # replaced by the one launcher below
$vbs = Join-Path $startup "FinancialDashboard.vbs"
$cmds = "run_scheduler.cmd", "run_api.cmd", "run_web.cmd" | ForEach-Object { Join-Path $repo "scripts\$_" }
$lines = @('Set sh = CreateObject("WScript.Shell")')
foreach ($c in $cmds) { $lines += "sh.Run """"""$c"""""", 0, False" }
$lines -join "`r`n" | Set-Content -Path $vbs -Encoding ASCII

# Start now whatever is not already running. The scheduler is matched on its own command line;
# the servers by their ports (their watchdogs would skip a busy port anyway).
function Start-Hidden([string]$cmd) {
  Start-Process -FilePath "cmd.exe" -ArgumentList "/c `"$cmd`"" -WindowStyle Hidden
}
$sched = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like "*financial-dashboard.exe*scheduler*" }
if (-not $sched) { Start-Hidden $cmds[0]; Write-Output "started: scheduler" } else { Write-Output "already running: scheduler" }
# a second watchdog would sit idle next to the first, so start one only where none is running
foreach ($w in @(@{ cmd = $cmds[1]; name = "API (port 8210)" }, @{ cmd = $cmds[2]; name = "website (port 3210)" })) {
  $leaf = Split-Path $w.cmd -Leaf
  $running = Get-CimInstance Win32_Process -Filter "Name='cmd.exe'" |
    Where-Object { $_.CommandLine -like "*$leaf*" }
  if (-not $running) { Start-Hidden $w.cmd; Write-Output "watchdog started: $($w.name)" }
  else { Write-Output "already running: watchdog for $($w.name)" }
}
Write-Output "startup launcher: $vbs"
