# Dumps the Postgres database named in .env to data\backup\financial_dashboard_<date>.dump
# (custom format, compressed; restore with scripts\restore_db.ps1). Keeps the newest 14 dumps.
# Run from anywhere:  .\scripts\backup_db.ps1

$repo = Split-Path -Parent $PSScriptRoot
$line = Get-Content (Join-Path $repo ".env") | Where-Object { $_ -match '^DATABASE_URL=postgresql' } | Select-Object -First 1
if (-not $line) { Write-Error "DATABASE_URL in .env is not a Postgres URL"; exit 1 }
# pg_dump wants a plain libpq URI: drop SQLAlchemy's "+psycopg" driver suffix
$uri = ($line -replace '^DATABASE_URL=', '') -replace '^postgresql\+\w+://', 'postgresql://'

$pgBin = (Get-ChildItem "C:\Program Files\PostgreSQL" -Directory | Sort-Object Name -Descending | Select-Object -First 1).FullName + "\bin"
$dir = Join-Path $repo "data\backup"
New-Item -ItemType Directory -Force $dir | Out-Null
$out = Join-Path $dir ("financial_dashboard_{0}.dump" -f (Get-Date -Format "yyyyMMdd_HHmm"))

& "$pgBin\pg_dump.exe" --dbname=$uri --format=custom --file=$out
if ($LASTEXITCODE -ne 0) { Write-Error "pg_dump failed"; exit 1 }

Get-ChildItem $dir -Filter "*.dump" | Sort-Object LastWriteTime -Descending | Select-Object -Skip 14 | Remove-Item -Force
"{0}  ({1:N1} MB)" -f $out, ((Get-Item $out).Length / 1MB)
