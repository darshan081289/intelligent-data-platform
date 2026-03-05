# ─────────────────────────────────────────────────────────────────────────────
# export-db.ps1 — Export the running Docker PostgreSQL database to a SQL file
#
# Usage (from the project root):
#   .\scripts\export-db.ps1
#
# Output:
#   database-dump.sql  (in the project root)
#
# The resulting file can be shared alongside the codebase so another developer
# can restore it with:
#   .\scripts\restore-db.ps1
# or manually:
#   Get-Content database-dump.sql | docker exec -i <container> psql -U idp_user -d idp_db
# ─────────────────────────────────────────────────────────────────────────────

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$DockerDir   = Join-Path $ProjectRoot "infrastructure\docker"
$DumpFile    = Join-Path $ProjectRoot "database-dump.sql"

Write-Host "[*] Finding PostgreSQL container..." -ForegroundColor Cyan

$containerId = docker compose -f "$DockerDir\docker-compose.infra.yml" ps -q postgres 2>$null
if (-not $containerId) {
    Write-Host "[!] PostgreSQL container is not running." -ForegroundColor Red
    Write-Host "  Start infrastructure first: docker compose -f infrastructure\docker\docker-compose.infra.yml up -d"
    exit 1
}

Write-Host "  Container: $containerId" -ForegroundColor Gray
Write-Host "[*] Exporting database to $DumpFile ..." -ForegroundColor Cyan

docker exec $containerId pg_dump `
    --username idp_user `
    --no-password `
    --format plain `
    --no-owner `
    --no-acl `
    idp_db | Set-Content -Path $DumpFile -Encoding UTF8

$size = (Get-Item $DumpFile).Length
Write-Host "  [OK] $DumpFile ($([math]::Round($size/1KB, 1)) KB)" -ForegroundColor Green
Write-Host ""
Write-Host "  Share 'database-dump.sql' alongside the repository." -ForegroundColor Yellow
Write-Host "  The recipient can restore it with:"
Write-Host "    .\scripts\restore-db.ps1" -ForegroundColor White
