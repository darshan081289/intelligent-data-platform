.PHONY: help install setup run api dashboard test lint fmt docker-up docker-down docker-logs clean migrate seed docs

PYTHON   := backend/.venv/bin/python
PIP      := backend/.venv/bin/pip
UVICORN  := backend/.venv/bin/uvicorn
PYTEST   := backend/.venv/bin/pytest
RUFF     := backend/.venv/bin/ruff
FRONTEND := dashboard/frontend

# ── Help ────────────────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "  Intelligent Data Analytics Platform — Make Targets"
	@echo "  ─────────────────────────────────────────────────────"
	@echo "  install       Install all Python + Node.js dependencies"
	@echo "  setup         Full first-time setup (install + docker-up + migrate)"
	@echo ""
	@echo "  run           Start API + dashboard in dev mode"
	@echo "  api           Start API server only (hot-reload)"
	@echo "  dashboard     Start Next.js dashboard only"
	@echo ""
	@echo "  docker-up     Bring up all Docker Compose services"
	@echo "  docker-down   Tear down Docker Compose services"
	@echo "  docker-logs   Tail all container logs"
	@echo ""
	@echo "  test          Run full test suite"
	@echo "  lint          Run ruff linter"
	@echo "  fmt           Auto-format with ruff"
	@echo ""
	@echo "  migrate       Run Alembic DB migrations"
	@echo "  seed          Seed the database with sample data"
	@echo "  clean         Remove caches, venv, build artefacts"
	@echo ""

# ── Installation ────────────────────────────────────────────────────────────
install: install-python install-node

install-python:
	@echo "► Installing Python dependencies..."
	cd backend && python3 -m venv .venv && \
	  .venv/bin/pip install --quiet --upgrade pip && \
	  .venv/bin/pip install --quiet -r requirements.txt
	@echo "✅ Python OK"

install-node:
	@echo "► Installing Node.js dependencies..."
	cd $(FRONTEND) && npm install --silent
	@echo "✅ Node.js OK"

# ── First-time Setup ────────────────────────────────────────────────────────
setup:
	@[ -f configs/.env ] || cp configs/.env.example configs/.env
	$(MAKE) install
	$(MAKE) docker-up
	sleep 8
	$(MAKE) migrate
	@echo ""
	@echo "✅ Setup complete!  Run: make run"

# ── Running ─────────────────────────────────────────────────────────────────
run:
	$(MAKE) -j2 api dashboard

api:
	cd backend && ../.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

dashboard:
	cd $(FRONTEND) && npm run dev

# ── Docker ──────────────────────────────────────────────────────────────────
docker-up:
	cd infrastructure/docker && docker compose up -d --remove-orphans

docker-down:
	cd infrastructure/docker && docker compose down

docker-logs:
	cd infrastructure/docker && docker compose logs -f

docker-build:
	cd infrastructure/docker && docker compose build --no-cache

# ── Testing ─────────────────────────────────────────────────────────────────
test:
	cd backend && ../.venv/bin/pytest ../tests -v --tb=short --cov=. --cov-report=term-missing

test-api:
	cd backend && ../.venv/bin/pytest ../tests/test_api.py -v

test-data:
	cd backend && ../.venv/bin/pytest ../tests/test_data_platform.py -v

test-ml:
	cd backend && ../.venv/bin/pytest ../tests/test_ml_platform.py -v

# ── Linting / Formatting ────────────────────────────────────────────────────
lint:
	cd backend && ../.venv/bin/ruff check . --fix

fmt:
	cd backend && ../.venv/bin/ruff format .

type-check:
	cd $(FRONTEND) && npx tsc --noEmit

# ── Database ────────────────────────────────────────────────────────────────
migrate:
	cd backend && ../.venv/bin/alembic upgrade head

migrate-create:
	@read -p "Migration name: " name; \
	cd backend && ../.venv/bin/alembic revision --autogenerate -m "$$name"

seed:
	cd backend && ../.venv/bin/python scripts/seed_db.py

# ── Documentation ───────────────────────────────────────────────────────────
docs:
	@echo "Docs available at: docs/architecture.md  docs/deployment-guide.md"

# ── Clean ───────────────────────────────────────────────────────────────────
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	rm -rf backend/.venv
	rm -rf $(FRONTEND)/node_modules $(FRONTEND)/.next
	@echo "✅ Clean done"
