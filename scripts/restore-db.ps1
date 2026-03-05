# ─────────────────────────────────────────────────────────────────────────────
# restore-db.ps1 — Restore a SQL dump into the running Docker PostgreSQL
#
# Usage (from the project root):
#   .\scripts\restore-db.ps1
#   .\scripts\restore-db.ps1 -DumpPath .\path\to\custom-dump.sql
# ─────────────────────────────────────────────────────────────────────────────

param(
    [string]$DumpPath = ""
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$DockerDir   = Join-Path $ProjectRoot "infrastructure\docker"

# Default dump location
if (-not $DumpPath) {
    $DumpPath = Join-Path $ProjectRoot "database-dump.sql"
}

if (-not (Test-Path $DumpPath)) {
    Write-Host "✖ Dump file not found: $DumpPath" -ForegroundColor Red
    Write-Host "  Run .\scripts\export-db.ps1 first, or provide a path with -DumpPath"
    exit 1
}

Write-Host "[*] Finding PostgreSQL container..." -ForegroundColor Cyan
$containerId = docker compose -f "$DockerDir\docker-compose.infra.yml" ps -q postgres 2>$null
if (-not $containerId) {
    Write-Host "[!] PostgreSQL container is not running." -ForegroundColor Red
    Write-Host "  Start infrastructure first: docker compose -f infrastructure\docker\docker-compose.infra.yml up -d"
    exit 1
}

Write-Host "  Container: $containerId" -ForegroundColor Gray
Write-Host "[*] Restoring $DumpPath into idp_db ..." -ForegroundColor Cyan

Get-Content $DumpPath | docker exec -i $containerId psql -U idp_user -d idp_db -q

Write-Host "  [OK] Database restored successfully." -ForegroundColor Green
Write-Host ""
Write-Host "  You can now start the platform:" -ForegroundColor Yellow
Write-Host "    .\scripts\start-dev.ps1" -ForegroundColor White
