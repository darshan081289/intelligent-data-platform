#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# Intelligent Data Analytics Platform — Local Setup Script
# ─────────────────────────────────────────────────────────────────────────────
set -e

echo "═══════════════════════════════════════════════════════════════"
echo "  Intelligent Data Analytics Platform — Setup"
echo "═══════════════════════════════════════════════════════════════"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# 1. Check prerequisites
command -v python3 >/dev/null 2>&1 || { echo "❌ Python 3.11+ required"; exit 1; }
command -v node    >/dev/null 2>&1 || { echo "❌ Node.js 20+ required"; exit 1; }
command -v docker  >/dev/null 2>&1 || { echo "❌ Docker required"; exit 1; }
echo "✅ Prerequisites OK"

# 2. Copy .env if missing
if [ ! -f configs/.env ]; then
  cp configs/.env.example configs/.env
  echo "✅ Created configs/.env from .env.example (edit with your values)"
else
  echo "✅ configs/.env already exists"
fi

# 3. Backend Python environment
echo ""
echo "📦 Installing backend Python dependencies..."
cd "$ROOT/backend"
python3 -m venv .venv 2>/dev/null || true
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate 2>/dev/null || true
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
echo "✅ Backend dependencies installed"

# 4. Frontend Node dependencies
echo ""
echo "📦 Installing frontend Node.js dependencies..."
cd "$ROOT/dashboard/frontend"
npm install --silent
echo "✅ Frontend dependencies installed"

# 5. Start infrastructure services (Docker Compose)
echo ""
echo "🚀 Starting infrastructure services (Docker Compose)..."
cd "$ROOT/infrastructure/docker"
docker compose up -d --remove-orphans
echo "✅ Infrastructure services started"

# 6. Wait for Postgres
echo ""
echo "⏳ Waiting for PostgreSQL to be ready..."
until docker compose exec -T postgres pg_isready -U idp_user -d idp_db >/dev/null 2>&1; do
  sleep 2; printf "."
done
echo ""
echo "✅ PostgreSQL ready"

# 7. Start the API
echo ""
echo "🔥 Starting API server on http://localhost:8000 ..."
cd "$ROOT/backend"
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate 2>/dev/null || true
nohup uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload > /tmp/idp-api.log 2>&1 &
echo "✅ API started (logs: /tmp/idp-api.log)"

# 8. Start dashboard
echo ""
echo "🌐 Starting Dashboard on http://localhost:3000 ..."
cd "$ROOT/dashboard/frontend"
nohup npm run dev > /tmp/idp-dashboard.log 2>&1 &
echo "✅ Dashboard started (logs: /tmp/idp-dashboard.log)"

echo ""
echo "═══════════════════════════════════════════════════════════════"
echo "  ✅ Platform is running!"
echo "─────────────────────────────────────────────────────────────"
echo "  API:        http://localhost:8000"
echo "  API Docs:   http://localhost:8000/docs"
echo "  Dashboard:  http://localhost:3000"
echo "  MLflow:     http://localhost:5000"
echo "  MinIO UI:   http://localhost:9001"
echo "  Grafana:    http://localhost:3001  (admin / admin123)"
echo "  Prometheus: http://localhost:9090"
echo "  Weaviate:   http://localhost:8080"
echo "═══════════════════════════════════════════════════════════════"
