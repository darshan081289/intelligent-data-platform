# Architecture Guide

## System Architecture

The Intelligent Data Analytics Platform follows a **layered microservices architecture** designed for enterprise scalability, observability, and cloud-agnostic deployment.

```
┌─────────────────────────────────────────────────────────────────┐
│                        Data Sources                              │
│  Databases  │  Files  │  REST APIs  │  Kafka  │  IoT Streams    │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│                    Data Ingestion Layer                           │
│  PostgreSQL │ MySQL │ MongoDB │ CSV/Excel/JSON │ REST │ Kafka    │
│  Schema Detection │ Validation │ CDC │ Schema Registry           │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│                  Lakehouse Storage (Medallion)                    │
│  Bronze (Raw) → Silver (Cleaned) → Gold (Analytics Ready)        │
│  S3/MinIO + PyArrow Parquet │ ACID │ Schema Evolution            │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│               Data Transformation Pipelines                       │
│  ETL │ Deduplication │ Enrichment │ Anomaly Detection │ Joins    │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│                      Feature Store                                │
│  Registry │ Versioning │ Online (Redis) │ Offline (Parquet)     │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│                   ML Platform                                     │
│  AutoML │ Classification │ Regression │ Forecasting │ Clustering │
│  XGBoost │ LightGBM │ PyTorch │ Prophet │ ARIMA │ LSTM          │
│  MLflow Tracking │ Hyperparameter Tuning │ Cross-Validation      │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│                   Model Serving Layer                             │
│  Real-time Inference │ Batch Inference │ A/B Testing             │
│  Model Registry │ Champion/Challenger │ Canary Deployments       │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│              Decision Intelligence Engine                         │
│  Rule Engine │ ML Predictions │ Business Rules │ Optimization    │
│  Retention │ Pricing │ Inventory │ Marketing │ Fraud             │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│                Analytics & Dashboard                              │
│  React/Next.js │ KPI Dashboards │ Forecast Visualizations        │
│  NL Analytics │ Real-time Metrics │ Cohort Analysis              │
└─────────────────────────────────────────────────────────────────┘
```

## Service Interactions

### API Gateway (FastAPI)
All external requests flow through the FastAPI backend at `backend/api/main.py`.  
Routes are versioned under `/api/v1/`.

### Data Flow
1. **Ingest** — Data arrives via REST, file upload, or Kafka
2. **Land** — Written to Bronze layer (raw S3 Parquet)
3. **Transform** — Cleaned, join-enriched, written to Silver
4. **Aggregate** — Business-level aggregations written to Gold
5. **Feature** — Key signals registered in Feature Store
6. **Train** — AutoML pipeline trains models, logs to MLflow
7. **Serve** — Champion model loaded for real-time inference
8. **Decide** — Decision Engine combines predictions + rules

### Security Perimeter
```
Internet → Load Balancer (TLS) → Ingress → API Pod
                                          │
                               JWT verification
                                          │
                               RBAC role check
                                          │
                              Business logic handler
```

## Technology Decisions

| Concern | Choice | Rationale |
|---|---|---|
| API Framework | FastAPI | Async, typed, OpenAPI-native |
| ORM | SQLAlchemy 2.0 | Async, type-safe mapped columns |
| ML Tracking | MLflow | Open-source, self-hosted, framework-agnostic |
| Feature Store | Redis (online) + Parquet (offline) | Low latency + cost-effective batch |
| Vector DB | Weaviate | Open-source, gRPC, multi-modal |
| Streaming | Kafka | Industry standard, durable |
| Object Storage | S3/MinIO | Cloud-agnostic, Parquet-native |
| Orchestration | Kubernetes + HPA | Production-grade auto-scaling |
| IaC | Terraform | Multi-cloud, module ecosystem |
| Observability | OpenTelemetry + Prometheus + Grafana | Vendor-neutral traces + metrics |

## Deployment Topologies

### Local (Docker Compose)
```bash
docker-compose -f infrastructure/docker/docker-compose.yml up -d
```
All services run locally. MinIO replaces S3.

### Kubernetes (Any Cloud)
```bash
kubectl apply -k infrastructure/kubernetes/
```
Uses EKS/GKE/AKS with HPA for auto-scaling.

### Cloud-Specific (Terraform)
```bash
cd infrastructure/terraform
terraform init
terraform plan -var="environment=staging"
terraform apply
```
Provisions VPC, EKS, RDS, ElastiCache, S3 on AWS.

## Scaling Considerations

- **API Pods**: Scale horizontally via HPA (CPU ≥ 70%)
- **ML Training**: Offload to dedicated node pool with GPU support
- **Kafka**: Increase partition count for higher throughput
- **Feature Store**: Redis Cluster for high-volume online serving
- **Lakehouse**: Partition by date; use Delta Lake for ACID at scale
