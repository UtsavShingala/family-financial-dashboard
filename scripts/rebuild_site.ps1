# Builds the website for production and switches the running site over to it. Run after a code
# change to web\ (or after pulling one):  .\scripts\rebuild_site.ps1
#
# The build is heavy (a minute or two of CPU and ~1 GB RAM), so run it when no other heavy job is
# going. On success it writes web\.next\PROD_READY and stops the server on port 3210; the watchdog
# in run_web.cmd starts the production server within 10 s. On failure it removes PROD_READY, so the
# watchdog falls back to the dev server rather than serving an old build.

$repo = Split-Path -Parent $PSScriptRoot
$web = Join-Path $repo "web"
$marker = Join-Path $web ".next\PROD_READY"

Push-Location $web
try {
  & npm.cmd run build
  $ok = $LASTEXITCODE -eq 0
} finally {
  Pop-Location
}

if ($ok) {
  Set-Content -Path $marker -Value (Get-Date -Format "yyyy-MM-dd HH:mm") -Encoding ASCII
  Write-Output "build ok: production mode on"
} else {
  if (Test-Path $marker) { Remove-Item $marker }
  Write-Output "build FAILED: the website stays on the dev server"
}

# Stop whatever serves 3210 (the dev or the old production server) by its process, never by a
# command-line pattern: a pattern once matched the wrong process and took the site down.
$owner = (Get-NetTCPConnection -State Listen -LocalPort 3210 -ErrorAction SilentlyContinue).OwningProcess |
  Select-Object -First 1
if ($owner) {
  & taskkill.exe /PID $owner /T /F | Out-Null
  Write-Output "stopped the old server (PID $owner); the watchdog restarts it within 10 s"
}
