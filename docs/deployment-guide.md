# Deployment Guide

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | 3.11+ | Backend runtime |
| Node.js | 20+ | Frontend build |
| Docker | 24+ | Container runtime |
| Docker Compose | 2.24+ | Local orchestration |
| kubectl | 1.29+ | Kubernetes CLI |
| Terraform | 1.5+ | Infrastructure as Code |
| AWS CLI | 2.x | Cloud provider CLI |

## Environment Setup

### 1. Clone and configure

```bash
cp configs/.env.example configs/.env
# Edit configs/.env with your actual values
```

### 2. Local development (Docker Compose)

```bash
# Start all infrastructure services
docker-compose -f infrastructure/docker/docker-compose.yml up -d

# Verify services are healthy
docker-compose -f infrastructure/docker/docker-compose.yml ps

# View logs
docker-compose -f infrastructure/docker/docker-compose.yml logs -f api
```

**Service URLs (local):**
| Service | URL |
|---|---|
| API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| Dashboard | http://localhost:3000 |
| MLflow | http://localhost:5000 |
| MinIO | http://localhost:9001 |
| Grafana | http://localhost:3001 |
| Prometheus | http://localhost:9090 |
| Weaviate | http://localhost:8080 |

### 3. Run the API locally (without Docker)

```bash
cd backend
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000
```

### 4. Run the Dashboard locally

```bash
cd dashboard/frontend
npm install
npm run dev
# Open http://localhost:3000
```

### 5. Run tests

```bash
pip install -r backend/requirements.txt
pytest tests/ -v --cov=backend --cov=data-platform --cov=ml-platform
```

## Kubernetes Deployment

### 1. Create namespace and secrets

```bash
kubectl create namespace idp

kubectl create secret generic idp-secrets \
  --from-literal=database_url="postgresql+asyncpg://user:pass@rds-host/idp_db" \
  --from-literal=redis_url="redis://elasticache-host:6379/0" \
  --from-literal=jwt_secret_key="your-strong-jwt-secret" \
  --from-literal=api_secret_key="your-strong-api-secret" \
  --namespace=idp
```

### 2. Build and push images

```bash
# API
docker build -f infrastructure/docker/Dockerfile.api -t your-registry/idp-api:latest backend/
docker push your-registry/idp-api:latest

# Dashboard
docker build -f infrastructure/docker/Dockerfile.dashboard -t your-registry/idp-dashboard:latest dashboard/frontend/
docker push your-registry/idp-dashboard:latest
```

### 3. Apply Kubernetes manifests

```bash
kubectl apply -f infrastructure/kubernetes/api-deployment.yaml
```

### 4. Verify deployment

```bash
kubectl get pods -n idp
kubectl get services -n idp
kubectl get ingress -n idp
```

## AWS Deployment (Terraform)

### 1. Initialize Terraform

```bash
cd infrastructure/terraform
terraform init
```

### 2. Configure variables

```bash
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your values
```

### 3. Plan and apply

```bash
terraform plan -var="environment=staging" -out=plan.tfplan
terraform apply plan.tfplan
```

### 4. Configure kubectl

```bash
aws eks update-kubeconfig --region us-east-1 --name idp-staging
kubectl get nodes
```

## Monitoring Setup

### Grafana Dashboards

1. Navigate to http://localhost:3001 (or your Grafana URL)
2. Login with admin / admin123 (change in production)
3. Import dashboards from `infrastructure/docker/grafana/` 

### Key Metrics to Monitor

| Metric | Alert Threshold |
|---|---|
| `http_request_duration_seconds p99` | > 2s |
| `http_requests_total{status="5xx"}` | > 1% error rate |
| Model drift score (PSI) | > 0.2 |
| Prediction latency p95 | > 500ms |
| Pipeline failure rate | > 5% |
| Feature store cache hit rate | < 80% |

## Security Checklist

- [ ] Change all default passwords in `.env`
- [ ] Enable TLS/HTTPS for all external endpoints
- [ ] Set `ALLOWED_ORIGINS` to production domains only
- [ ] Rotate JWT secret key quarterly
- [ ] Enable RDS deletion protection in production
- [ ] Configure S3 bucket policies (least privilege)
- [ ] Enable CloudTrail / audit logging
- [ ] Review RBAC roles — enforce principle of least privilege
- [ ] Enable PII masking (`PII_MASKING_ENABLED=true`)
