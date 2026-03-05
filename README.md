# Intelligent Data Analytics Platform

A production-grade, enterprise-ready AI + ML Decision Intelligence System for business decision support.

## Architecture Overview

```
Data Sources → Ingestion → Lakehouse → Transformation → Feature Store
    → ML Platform → Model Serving → Decision Engine → Dashboard
```

## Platform Capabilities

| Capability | Description |
|---|---|
| Data Ingestion | DB, file, API, streaming connectors |
| Lakehouse | Bronze/Silver/Gold medallion architecture |
| ML Training | Classification, regression, clustering, forecasting |
| NLP Engine | Sentiment, NER, summarization, RAG pipeline |
| Vision Engine | Classification, detection, OCR |
| Streaming | Real-time Kafka + Spark processing |
| Decision Intelligence | Rule + ML-driven recommendations |
| Dashboards | React/Next.js KPI & forecast visualizations |
| MLOps | MLflow experiment tracking, model registry, CI/CD |
| Security | RBAC, JWT, OAuth2, PII masking, audit logs |

## Repository Structure

```
intelligent-data-platform/
├── backend/               # FastAPI backend services
│   ├── api/               # Route handlers
│   ├── services/          # Business logic
│   ├── auth/              # Authentication & authorization
│   ├── governance/        # Data governance
│   └── monitoring/        # Observability
├── data-platform/         # Data engineering
│   ├── ingestion/         # Connectors & ingestors
│   ├── lakehouse/         # Bronze/Silver/Gold layers
│   ├── transformations/   # ETL pipelines
│   └── feature_store/     # Feature registry & serving
├── ml-platform/           # Machine learning
│   ├── training/          # Model training pipelines
│   ├── experiments/       # Experiment tracking
│   ├── registry/          # Model registry
│   ├── inference/         # Model serving
│   ├── forecasting/       # Time series forecasting
│   └── causal/            # Causal inference
├── nlp-engine/            # NLP analytics
│   ├── sentiment/
│   ├── topic/
│   ├── ner/
│   ├── summarization/
│   └── rag/
├── vision-engine/         # Computer vision
│   ├── classification/
│   ├── detection/
│   └── ocr/
├── streaming/             # Real-time analytics
│   ├── kafka/
│   └── processors/
├── decision-engine/       # Decision intelligence
├── dashboard/             # Frontend
│   ├── frontend/
│   └── ui/
├── infrastructure/        # IaC & containers
│   ├── docker/
│   ├── kubernetes/
│   └── terraform/
├── configs/               # Configuration files
├── scripts/               # Utility scripts
├── tests/                 # Test suites
└── docs/                  # Documentation
```

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 20+
- Docker & Docker Compose
- kubectl (for Kubernetes)

### Local Development

```bash
# 1. Clone and set up environment
cp configs/.env.example configs/.env

# 2. Start all services with Docker Compose
docker-compose -f infrastructure/docker/docker-compose.yml up -d

# 3. Install backend dependencies
cd backend && pip install -r requirements.txt

# 4. Start the API server
uvicorn api.main:app --reload --port 8000

# 5. Start the dashboard
cd dashboard/frontend && npm install && npm run dev
```

### API Documentation
Visit `http://localhost:8000/docs` after starting the backend.

## Technology Stack

**Backend:** Python, FastAPI, Pydantic, SQLAlchemy  
**ML:** scikit-learn, XGBoost, LightGBM, PyTorch, TensorFlow  
**NLP:** Hugging Face Transformers, LangChain  
**Vision:** OpenCV, YOLO, Tesseract  
**Data:** Apache Spark, Delta Lake, dbt, Great Expectations  
**Streaming:** Apache Kafka, Spark Streaming  
**MLOps:** MLflow, Kubeflow  
**Frontend:** React, Next.js, TypeScript, TailwindCSS, Recharts  
**Infrastructure:** Docker, Kubernetes, Terraform  
**Monitoring:** Prometheus, Grafana, OpenTelemetry  
**Security:** JWT, OAuth2, RBAC  

## Running Tests

```bash
pytest tests/ -v --cov=backend --cov=data-platform --cov=ml-platform
```

## Deployment

See [docs/deployment-guide.md](docs/deployment-guide.md) for cloud deployment to AWS, Azure, or GCP.
