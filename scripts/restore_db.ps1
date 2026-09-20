# Restores a dump made by backup_db.ps1 into the database named in .env.
# DESTRUCTIVE: objects in the target database are dropped and recreated from the dump.
# Usage:  .\scripts\restore_db.ps1 -Dump data\backup\financial_dashboard_20260920_2245.dump
param([Parameter(Mandatory = $true)][string]$Dump)

$repo = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path $Dump)) { Write-Error "dump not found: $Dump"; exit 1 }
$line = Get-Content (Join-Path $repo ".env") | Where-Object { $_ -match '^DATABASE_URL=postgresql' } | Select-Object -First 1
if (-not $line) { Write-Error "DATABASE_URL in .env is not a Postgres URL"; exit 1 }
$uri = ($line -replace '^DATABASE_URL=', '') -replace '^postgresql\+\w+://', 'postgresql://'
$pgBin = (Get-ChildItem "C:\Program Files\PostgreSQL" -Directory | Sort-Object Name -Descending | Select-Object -First 1).FullName + "\bin"

$answer = Read-Host "This replaces the contents of the database in .env with $Dump. Type YES to continue"
if ($answer -ne "YES") { "cancelled"; exit 0 }
& "$pgBin\pg_restore.exe" --dbname=$uri --clean --if-exists --no-owner $Dump
if ($LASTEXITCODE -ne 0) { Write-Error "pg_restore reported errors"; exit 1 }
"restored from $Dump"
