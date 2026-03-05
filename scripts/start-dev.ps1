# ─────────────────────────────────────────────────────────────────────────────
# start-dev.ps1 — One-click development startup for Windows
#
# Usage (from the project root):
#   .\scripts\start-dev.ps1
#
# What it does:
#   1. Verifies prerequisites (Docker, Python, Node.js)
#   2. Starts Docker infrastructure containers
#   3. Waits for PostgreSQL to become healthy
#   4. Starts the FastAPI backend in a new PowerShell window
#   5. Starts the Next.js dashboard in a new PowerShell window
#   6. Opens http://localhost:3000 in your default browser
# ─────────────────────────────────────────────────────────────────────────────

$ErrorActionPreference = "Stop"

# Resolve project root (the folder containing this scripts/ directory)
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendDir  = Join-Path $ProjectRoot "backend"
$FrontendDir = Join-Path $ProjectRoot "dashboard\frontend"
$DockerDir   = Join-Path $ProjectRoot "infrastructure\docker"
$Venv        = Join-Path $BackendDir ".venv\Scripts"

# ── Helper ───────────────────────────────────────────────────────────────────
function Write-Step($msg) { Write-Host "`n[*] $msg" -ForegroundColor Cyan }
function Write-OK($msg)   { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "  [!] $msg" -ForegroundColor Yellow }
function Write-Fail($msg) { Write-Host "  [X] $msg" -ForegroundColor Red; exit 1 }

# ── 1. Prerequisite checks ────────────────────────────────────────────────────
Write-Step "Checking prerequisites..."

# Docker
try { docker info *>$null } catch { Write-Fail "Docker is not running. Please start Docker Desktop first." }
Write-OK "Docker running"

# Python venv
if (-not (Test-Path (Join-Path $Venv "python.exe"))) {
    Write-Warn "Python venv not found at $Venv"
    Write-Warn "Run the following to create it:"
    Write-Warn "  cd backend; py -3 -m venv .venv; .\.venv\Scripts\pip install -r requirements-core.txt"
    Write-Fail "Python venv missing — see above."
}
Write-OK "Python venv found"

# Node modules
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Step "Installing Node.js dependencies..."
    Push-Location $FrontendDir
    npm install --silent
    Pop-Location
}
Write-OK "Node modules present"

# ── 2. Start infrastructure containers ───────────────────────────────────────
Write-Step "Starting Docker infrastructure..."

Push-Location $DockerDir
docker compose -f docker-compose.infra.yml up -d
Pop-Location

# ── 3. Wait for Postgres ──────────────────────────────────────────────────────
Write-Step "Waiting for PostgreSQL to become healthy..."
$maxWait = 60
$elapsed = 0
do {
    Start-Sleep -Seconds 3
    $elapsed += 3
    $status = docker inspect --format '{{.State.Health.Status}}' `
        (docker compose -f "$DockerDir\docker-compose.infra.yml" ps -q postgres) 2>$null
} while ($status -ne "healthy" -and $elapsed -lt $maxWait)

if ($status -eq "healthy") {
    Write-OK "PostgreSQL healthy"
} else {
    Write-Warn "PostgreSQL did not become healthy within $maxWait s — continuing anyway"
}

# ── 4. Start FastAPI backend ──────────────────────────────────────────────────
Write-Step "Starting FastAPI backend on http://localhost:8000 ..."

$apiCmd = @"
`$host.UI.RawUI.WindowTitle = 'IDP — API Server'
`$env:DATABASE_URL         = 'postgresql+asyncpg://idp_user:idp_password@localhost:5433/idp_db'
`$env:REDIS_URL             = 'redis://localhost:6379/0'
`$env:JWT_SECRET_KEY        = 'dev-secret-key-change-in-production'
`$env:API_SECRET_KEY        = 'dev-api-key-change-in-production'
`$env:MLFLOW_TRACKING_URI   = 'http://localhost:5000'
`$env:PYTHONPATH            = '$BackendDir'
Set-Location '$BackendDir'
& '$Venv\uvicorn.exe' api.main:app --host 0.0.0.0 --port 8000
Read-Host 'API server stopped. Press Enter to close'
"@

Start-Process powershell -ArgumentList "-NoExit", "-Command", $apiCmd

Start-Sleep -Seconds 5

# ── 5. Start Next.js dashboard ────────────────────────────────────────────────
Write-Step "Starting Next.js dashboard on http://localhost:3000 ..."

$dashCmd = @"
`$host.UI.RawUI.WindowTitle = 'IDP — Dashboard'
`$env:NEXT_PUBLIC_API_URL = 'http://localhost:8000'
Set-Location '$FrontendDir'
npm run dev
Read-Host 'Dashboard stopped. Press Enter to close'
"@

Start-Process powershell -ArgumentList "-NoExit", "-Command", $dashCmd

Start-Sleep -Seconds 6

# ── 6. Open browser ───────────────────────────────────────────────────────────
Write-Step "Opening dashboard in browser..."
Start-Process "http://localhost:3000"

Write-Host ""
Write-Host "══════════════════════════════════════════════════════" -ForegroundColor Magenta
Write-Host "  Platform running!  Services:" -ForegroundColor Magenta
Write-Host "  Dashboard  →  http://localhost:3000" -ForegroundColor White
Write-Host "  API        →  http://localhost:8000" -ForegroundColor White
Write-Host "  API Docs   →  http://localhost:8000/docs" -ForegroundColor White
Write-Host "  MLflow     →  http://localhost:5000" -ForegroundColor White
Write-Host "  Grafana    →  http://localhost:3001  (admin / admin123)" -ForegroundColor White
Write-Host "  MinIO      →  http://localhost:9001  (minioadmin / minioadmin)" -ForegroundColor White
Write-Host "══════════════════════════════════════════════════════" -ForegroundColor Magenta
Write-Host ""
Write-Host "  Two new PowerShell windows have opened for the API and Dashboard."
Write-Host "  Close them to stop those services."
Write-Host ""
