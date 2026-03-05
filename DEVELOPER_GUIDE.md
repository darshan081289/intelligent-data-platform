# Intelligent Data Analytics Platform — Developer Setup Guide

This guide walks a new developer through cloning, configuring, and running the full platform on a local machine (Windows, macOS, or Linux).

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Prerequisites](#2-prerequisites)
3. [Project Structure](#3-project-structure)
4. [Step-by-Step Setup](#4-step-by-step-setup)
5. [Environment Variables](#5-environment-variables)
6. [Running the Platform](#6-running-the-platform)
7. [Restoring the Database](#7-restoring-the-database)
8. [Service URLs Reference](#8-service-urls-reference)
9. [Windows-Specific Notes](#9-windows-specific-notes)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│  Browser  →  Next.js Dashboard (port 3000)              │
│               ↓ REST calls                              │
│  FastAPI Backend (port 8000)                            │
│    ├── PostgreSQL  (Docker, port 5433)                  │
│    ├── Redis       (Docker, port 6379)                  │
│    ├── MLflow      (Docker, port 5000)                  │
│    ├── MinIO / S3  (Docker, port 9000)                  │
│    └── Kafka       (Docker, port 9092)                  │
│                                                         │
│  Monitoring: Prometheus (9090) + Grafana (3001)         │
└─────────────────────────────────────────────────────────┘
```

- **Backend** — Python 3.13, FastAPI, SQLAlchemy (async), Alembic, Pydantic v2
- **Frontend** — Next.js 14, React 18, Tailwind CSS, Zustand, TanStack Query
- **Infrastructure** — Docker Compose (8 containers). The backend + dashboard run directly on the host.

---

## 2. Prerequisites

Install all of the following before starting.

| Tool | Minimum Version | Download |
|------|----------------|----------|
| **Git** | any recent | https://git-scm.com |
| **Docker Desktop** | 4.x | https://www.docker.com/products/docker-desktop |
| **Python** | **3.11 – 3.13** | https://www.python.org/downloads/ |
| **Node.js** | **18 LTS or 20 LTS** | https://nodejs.org |
| **npm** | comes with Node.js | — |

> **Windows only:** Use the Python official installer from python.org and make sure to check **"Add Python to PATH"**. If you have multiple Python installs (e.g. Inkscape bundles its own Python) use `py -3` instead of `python`.

### Verify your installs

```bash
docker --version        # Docker version 28.x or later
python --version        # Python 3.11+ / On Windows: py -3 --version
node --version          # v18.x or v20.x
npm --version           # 9.x or 10.x
```

---

## 3. Project Structure

```
intelligent-data-platform/
├── backend/                  # FastAPI application
│   ├── api/                  # Route handlers
│   │   └── routes/           # auth, datasets, models, nlp, forecast …
│   ├── core/                 # Config, DB, auth helpers
│   ├── models/               # SQLAlchemy ORM models
│   ├── services/             # Business logic (NLP, ML, forecasting …)
│   ├── alembic/              # Database migrations
│   ├── requirements-core.txt # Python dependencies (Python 3.13 compatible)
│   └── requirements.txt      # Full requirements (may need Python ≤ 3.12)
│
├── dashboard/
│   └── frontend/             # Next.js 14 application
│       └── src/
│           ├── app/          # Pages (login, datasets, models, nlp …)
│           ├── components/   # Shared UI components
│           └── lib/          # API client, utilities
│
├── infrastructure/
│   └── docker/
│       ├── docker-compose.infra.yml   # Infrastructure containers (USE THIS)
│       └── prometheus.yml             # Prometheus scrape config
│
├── configs/
│   ├── .env.example          # Template — copy to configs/.env
│   └── .env                  # Your local secrets (git-ignored)
│
├── scripts/
│   ├── start-dev.ps1         # Windows one-click startup
│   └── export-db.ps1         # Export database to SQL file
│
└── DEVELOPER_GUIDE.md        # This file
```

---

## 4. Step-by-Step Setup

### Step 1 — Clone the repository

```bash
git clone <repository-url>
cd intelligent-data-platform
```

### Step 2 — Configure environment variables

```bash
# macOS / Linux
cp configs/.env.example configs/.env

# Windows (PowerShell)
Copy-Item configs\.env.example configs\.env
```

Open `configs/.env` in a text editor and review the values.  
For a **first run you don't need to change anything** — all defaults work locally.

> **Windows users:** If you already have PostgreSQL installed natively on port 5432 (e.g. PostgreSQL 15/16/17/18), Docker's postgres is mapped to **port 5433** to avoid the conflict. The default `DATABASE_URL` in `.env.example` already uses **5433**.

### Step 3 — Start infrastructure containers

Make sure Docker Desktop is running, then:

```bash
# From the project root
cd infrastructure/docker
docker compose -f docker-compose.infra.yml up -d
```

Wait ~30 seconds for all containers to become healthy:

```bash
docker compose -f docker-compose.infra.yml ps
```

All services should show `healthy` or `running`.

### Step 4 — Set up the Python backend

```bash
cd ../../backend          # back to project root, then into backend/

# Create virtual environment
python -m venv .venv      # Windows: py -3 -m venv .venv

# Activate it
# macOS/Linux:
source .venv/bin/activate
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements-core.txt

# Download NLP corpora (TextBlob)
python -m textblob.download_corpora
```

> **Note:** `requirements-core.txt` contains Python 3.13-compatible pinned packages. If you are on Python 3.11 or 3.12 you may also try `requirements.txt`.

### Step 5 — Set up the frontend

```bash
cd ../dashboard/frontend
npm install
```

### Step 6 — Start the backend API

Open a **new terminal** and run (set env vars first):

**macOS / Linux:**
```bash
export DATABASE_URL="postgresql+asyncpg://idp_user:idp_password@localhost:5433/idp_db"
export REDIS_URL="redis://localhost:6379/0"
export JWT_SECRET_KEY="dev-secret-key-change-in-production"
export API_SECRET_KEY="dev-api-key-change-in-production"
export MLFLOW_TRACKING_URI="http://localhost:5000"
export PYTHONPATH="$(pwd)/backend"

cd backend
.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

**Windows (PowerShell):**
```powershell
$env:DATABASE_URL     = "postgresql+asyncpg://idp_user:idp_password@localhost:5433/idp_db"
$env:REDIS_URL        = "redis://localhost:6379/0"
$env:JWT_SECRET_KEY   = "dev-secret-key-change-in-production"
$env:API_SECRET_KEY   = "dev-api-key-change-in-production"
$env:MLFLOW_TRACKING_URI = "http://localhost:5000"
$env:PYTHONPATH       = "c:\path\to\intelligent-data-platform\backend"

Set-Location backend
.\.venv\Scripts\uvicorn.exe api.main:app --host 0.0.0.0 --port 8000
```

You should see:
```
Application startup complete.
Uvicorn running on http://0.0.0.0:8000
```

The API **automatically creates all database tables** on first startup (no manual migration step needed).

### Step 7 — Start the dashboard

Open another **new terminal**:

```bash
cd dashboard/frontend

# macOS/Linux / Windows:
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

**Windows (PowerShell):**
```powershell
$env:NEXT_PUBLIC_API_URL = "http://localhost:8000"
Set-Location dashboard\frontend
npm run dev
```

Open http://localhost:3000 in your browser.

### Step 8 — Create your first user

Visit http://localhost:3000/login, switch to the **Register** tab, and create an account. The first user can use any email and password — they are stored in the local database.

---

## 5. Environment Variables

All variables live in `configs/.env` (git-ignored). Copy from `configs/.env.example`.

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://idp_user:idp_password@localhost:5433/idp_db` | Postgres connection (port **5433** for Docker) |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `JWT_SECRET_KEY` | `change-me` | Sign JWT tokens — **change in production** |
| `API_SECRET_KEY` | `change-me` | Internal API key — **change in production** |
| `MLFLOW_TRACKING_URI` | `http://localhost:5000` | MLflow experiment tracking |
| `S3_ENDPOINT_URL` | `http://localhost:9000` | MinIO S3-compatible storage |
| `S3_ACCESS_KEY` | `minioadmin` | MinIO root user |
| `S3_SECRET_KEY` | `minioadmin` | MinIO root password |
| `OPENAI_API_KEY` | *(empty)* | Optional — enables NL-to-SQL feature |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Frontend → backend URL |

---

## 6. Running the Platform

### Windows one-click startup

A convenience script is provided for Windows developers:

```powershell
# From the project root
.\scripts\start-dev.ps1
```

This script:
1. Checks Docker Desktop is running
2. Starts infra containers
3. Starts the API server in a background window
4. Starts the Next.js dashboard in another background window
5. Opens http://localhost:3000 in your browser

### Manual startup order (any OS)

1. Docker infra containers (step 3)
2. FastAPI backend (step 6)
3. Next.js dashboard (step 7)

---

## 7. Restoring the Database

If a database dump file (`.sql`) was provided alongside this project, restore it as follows:

### Option A — Restore into Docker container

```bash
# From the project root
docker exec -i $(docker compose -f infrastructure/docker/docker-compose.infra.yml ps -q postgres) \
  psql -U idp_user -d idp_db < database-dump.sql
```

**Windows (PowerShell):**
```powershell
$containerId = docker compose -f infrastructure\docker\docker-compose.infra.yml ps -q postgres
Get-Content database-dump.sql | docker exec -i $containerId psql -U idp_user -d idp_db
```

### Option B — After API startup (schema auto-created)

If no dump file was provided, simply start the API (Step 6) — it auto-creates all tables and you can register fresh users.

### Exporting the database (for sharing)

To export your current database run:

```powershell
# Windows
.\scripts\export-db.ps1

# macOS/Linux
docker exec $(docker compose -f infrastructure/docker/docker-compose.infra.yml ps -q postgres) \
  pg_dump -U idp_user idp_db > database-dump.sql
```

This creates `database-dump.sql` in the project root.

---

## 8. Service URLs Reference

| Service | URL | Credentials |
|---|---|---|
| **Dashboard** | http://localhost:3000 | Register a new account |
| **API** | http://localhost:8000 | JWT auth — login via `/api/v1/auth/login` |
| **API Docs (Swagger)** | http://localhost:8000/docs | No auth needed |
| **API ReDoc** | http://localhost:8000/redoc | No auth needed |
| **MLflow** | http://localhost:5000 | No auth |
| **MinIO Console** | http://localhost:9001 | `minioadmin` / `minioadmin` |
| **Grafana** | http://localhost:3001 | `admin` / `admin123` |
| **Prometheus** | http://localhost:9090 | No auth |
| **Kafka** | `localhost:9092` | No auth |
| **PostgreSQL** | `localhost:5433` | `idp_user` / `idp_password` |
| **Redis** | `localhost:6379` | No auth |

---

## 9. Windows-Specific Notes

### Port conflict with native PostgreSQL

If you have PostgreSQL installed natively on Windows, it owns port **5432**. The Docker container is therefore configured to use **port 5433**. Make sure `DATABASE_URL` uses `localhost:5433`.

### Python launcher

Use `py -3` instead of `python` if `python` points to a bundled Python (e.g. from Inkscape, ArcGIS, etc.):

```powershell
py -3 -m venv .venv
```

### PowerShell execution policy

If you cannot run `.ps1` scripts, run once as Administrator:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### Line endings

The project uses LF line endings. Configure Git to not convert them:

```bash
git config core.autocrlf false
```

---

## 10. Troubleshooting

### `Address already in use` on port 8000

```powershell
# Windows — find and kill the process
Get-NetTCPConnection -LocalPort 8000 -State Listen |
  Select-Object -ExpandProperty OwningProcess |
  ForEach-Object { Stop-Process -Id $_ -Force }
```

```bash
# macOS/Linux
lsof -ti:8000 | xargs kill -9
```

### `ModuleNotFoundError` when starting the API

Make sure your virtual environment is activated and `requirements-core.txt` was installed:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements-core.txt
```

### Postgres connection refused

1. Check the container is running: `docker ps | grep postgres`
2. Check the port — use **5433** not 5432 on Windows
3. Wait 10–15 seconds after `docker compose up` for the container to become healthy

### `npm run dev` error — missing `next.config.ts`

The config file is `next.config.mjs` (not `.ts`). This is already correct in the repo; if you see this error, ensure you haven't accidentally created a `.ts` version.

### TextBlob corpora not found

```bash
python -m textblob.download_corpora
```

### Docker containers not starting

1. Open Docker Desktop and check it is fully running
2. Run `docker info` — if it errors, Docker daemon is not running
3. On Windows, ensure WSL 2 is enabled: `wsl --install`

---

## Quick Reference

```
# Start everything (Windows)
.\scripts\start-dev.ps1

# Start infrastructure only
cd infrastructure\docker
docker compose -f docker-compose.infra.yml up -d

# Stop infrastructure
docker compose -f docker-compose.infra.yml down

# Stop and remove all data (fresh start)
docker compose -f docker-compose.infra.yml down -v

# View container logs
docker compose -f docker-compose.infra.yml logs -f

# Export database
.\scripts\export-db.ps1

# API health check
Invoke-RestMethod http://localhost:8000/health
```
