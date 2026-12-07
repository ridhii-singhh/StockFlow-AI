# StockFlow-AI

**Cloud-Native Intelligent Inventory Management using Microservices, Kubernetes, DevOps and MLOps**

An academic proof of concept for Digital Transformation-I (Group 6), integrating inventory operations, demand forecasting, decision support and cloud-native application delivery.

## Business problem and solution

Manual inventory planning can lead to stockouts, excess inventory and fragmented operational information. StockFlow-AI combines a centralized business dashboard, independently deployable services, historical demand analysis and replenishment recommendations. Container orchestration, automated testing, versioned release artifacts and monitoring support repeatable delivery.

## Architecture

```mermaid
flowchart TD
    U[Business user] --> F[Streamlit frontend]
    F --> P[Product API]
    F --> I[Inventory API]
    F --> O[Order API]
    F --> M[ML API]
    P --> DB[(PostgreSQL)]
    I --> DB
    O --> DB
    DB --> T[Batch ML pipeline]
    T --> A[Validated forecast artifacts]
    A --> M
    L[Locust] --> P
    P -->|metrics| PR[Prometheus]
    I -->|metrics| PR
    O -->|metrics| PR
    M -->|metrics| PR
    PR --> G[Grafana]
    CI[GitHub Actions] --> R[Versioned Docker release archive]
    R --> K[Manual Kubernetes deployment script]
    K --> F
    K --> P
    K --> I
    K --> O
    K --> M
```

PostgreSQL uses service-specific schemas within a shared instance. This is a deliberate PoC trade-off, rather than a physically separate database for every microservice. Kubernetes provides service discovery, readiness checks, persistent storage and horizontal scaling of the product service.

## Technology stack

| Layer | Technologies |
|---|---|
| Business services | Python, FastAPI, Uvicorn |
| Dashboard | Streamlit, Plotly, pandas |
| Database | PostgreSQL 16 |
| Machine learning | scikit-learn, pandas, NumPy |
| Containers and orchestration | Docker, Docker Compose, Kubernetes |
| CI and release delivery | GitHub Actions, PowerShell, SHA-256 |
| Monitoring and testing | Prometheus, Grafana, Locust, unittest |

## Repository structure

```text
StockFlow-AI/
├── .github/workflows/ci.yml
├── .env.example
├── database/               # Schema, synthetic seed data and indexes
├── services/
│   ├── product_service/
│   ├── inventory_service/
│   ├── order_service/
│   └── ml_service/         # API and committed forecast artifacts
├── frontend/               # Business and AI dashboards
├── k8s/                    # Kubernetes manifests
├── load-testing/           # Locust workload
├── monitoring/             # Prometheus and Grafana configuration
├── ml/                     # Training, forecasting and validation pipeline
│   └── results/            # Evaluation results and charts
├── scripts/                # Release and ML deployment scripts
├── tests/                  # Automated integration tests
├── results/                # Deployment and load-testing evidence
└── docker-compose.yml
```

## Quick start: Docker Compose

Prerequisites: Git, Docker Desktop with Linux containers (or compatible Docker Engine and Compose), and sufficient disk space. Commands below use Windows PowerShell from the repository root.

```powershell
git clone https://github.com/ridhii-singhh/StockFlow-AI.git
Set-Location StockFlow-AI
Copy-Item .env.example .env
notepad .env
```

Set `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` in `.env` using the project example. Do not commit real credentials. If an existing Kubernetes port-forward or another service occupies a required port, stop that forward or resolve the conflict before starting Compose.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Open the following local endpoints after startup:

| Service | URL |
|---|---|
| Dashboard | http://localhost:8501 |
| Product health | http://localhost:8001/health |
| Inventory health | http://localhost:8002/health |
| Order health | http://localhost:8003/health |
| ML health | http://localhost:8004/health |
| Product API documentation | http://localhost:8001/docs |
| Inventory API documentation | http://localhost:8002/docs |
| Order API documentation | http://localhost:8003/docs |
| ML API documentation | http://localhost:8004/docs |

```powershell
python -m unittest discover -s tests -v
```

Use the actual test output for the test count. To stop the Compose environment without deleting its database volume:

```powershell
docker compose down
```

Do not use `down -v` unless intentionally deleting the Compose database. Compose and Kubernetes use separate database volumes.

## Business capabilities and APIs

| Service | Representative endpoints |
|---|---|
| Product | `GET /products`, `GET /products/{sku}`, `GET /categories`, `POST /products` |
| Inventory | `GET /inventory`, `GET /inventory/{sku}`, `GET /inventory/summary`, `GET /inventory/low-stock` |
| Order | `GET /orders`, `POST /orders`, `GET /orders/summary`, `GET /orders/monthly-sales`, `GET /orders/top-products` |
| ML | `GET /ml/summary`, `GET /ml/model`, `GET /ml/model-comparison`, `GET /ml/backtest`, `GET /ml/forecast`, `GET /ml/forecast/daily`, `GET /ml/forecast/{sku}`, `GET /ml/recommendations` |

Each backend exposes `/health` and `/metrics`. FastAPI's `/docs` provides the authoritative request schemas. The dashboard includes overview, product and inventory management, order management, analytics, system health, demand forecasting and restocking recommendations. Order creation uses a database transaction to coordinate stock deduction and order insertion.

## Dataset and machine learning

The database is seeded with synthetic demonstration data: 1,000 products, 1,000 inventory records and 50,000 historical orders covering December 2025 through November 2026. Confirmed orders form the demand target. A complete SKU-date grid, calendar variables, lagged demand and shifted rolling statistics are used to construct features. Chronological splits prevent future observations entering the training features.

The training pipeline compares zero-demand and moving-average baselines with Random Forest and Histogram Gradient Boosting. Random Forest was selected using validation RMSE.

### Recorded evaluation

| Metric | Recorded result |
|---|---:|
| Test MAE | 1.3100 units |
| Test RMSE | 2.3859 units |
| Test R² | -0.0165 |
| Test WAPE | 171.39% |
| Seven-day aggregate backtest actual demand | 5,274 units |
| Seven-day aggregate backtest predicted demand | 5,304.04 units |
| Aggregate absolute percentage error | 0.57% |

The small aggregate error does not indicate high SKU-level accuracy. Negative R² and high WAPE highlight intermittent-demand forecasting limitations. See [model comparison](ml/results/model_comparison.csv), [model metadata](ml/results/model_metadata.json) and [backtest metrics](ml/results/seven_day_metrics.json) for recorded results.

### Forecast and replenishment

The committed demonstration forecast covers December 1–7, 2026, using a historical cutoff of November 30, 2026. It contains 7,000 SKU-day predictions and recommendations for 1,000 products. The recorded run forecasts approximately 5,267 units and recommends restocking 215 SKUs with 5,544 units in total. Recommendations use forecast demand, lead time, safety stock and current inventory. They do not automatically issue supplier purchase orders.

![Model RMSE comparison](ml/results/comparison_rmse.png)

![Daily demand](ml/results/daily_demand.png)

## Kubernetes deployment (Docker Desktop)

These bootstrap instructions target the local Docker Desktop single-node Kubernetes environment. Enable Kubernetes in Docker Desktop, select its context and ensure the node is Ready. For a fresh cluster, build or load the application images first. Do not reset an existing cluster or overwrite its credentials and persistent data unnecessarily.

```powershell
kubectl config use-context docker-desktop
kubectl get nodes
docker compose build
docker build -t stockflow-locust:1.0 ./load-testing
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
```

Create the database secret and initialization ConfigMap on a fresh namespace:

```powershell
kubectl create secret generic stockflow-db-secret --from-env-file=.env -n stockflow
kubectl create configmap stockflow-db-init --from-file=01-init.sql=database/init.sql --from-file=02-seed.sql=database/seed_large.sql --from-file=03-indexes.sql=database/indexes.sql -n stockflow
kubectl apply -f k8s/postgres-pvc.yaml
kubectl apply -f k8s/postgres.yaml
kubectl rollout status deployment/postgres -n stockflow --timeout=300s
kubectl apply -f k8s/product-service.yaml
kubectl apply -f k8s/inventory-service.yaml
kubectl apply -f k8s/order-service.yaml
kubectl apply -f k8s/ml-service.yaml
kubectl apply -f k8s/frontend.yaml
kubectl get deployments -n stockflow
kubectl get pods -n stockflow
```

The checked-in manifests use local images; they must be available to the Kubernetes node. Image availability depends on Docker Desktop's image store and cluster configuration. Verify the actual manifest image tags before deploying on a different environment.

Run each port-forward in its own terminal and keep it open:

```powershell
kubectl port-forward service/frontend 8502:8501 -n stockflow
```

Dashboard: http://localhost:8502

## Autoscaling and stress testing

The product service HPA is configured for 1–5 replicas with a 60% CPU utilization target. A functioning Kubernetes Metrics Server is required before HPA CPU metrics are available. Install a compatible Metrics Server release if the cluster does not already provide one; the repository includes a local development patch. Inspect that patch before applying it, as local TLS workarounds are not production security settings.

```powershell
kubectl top nodes
kubectl apply -f k8s/hpa.yaml
kubectl apply -f k8s/locust.yaml
kubectl get hpa -n stockflow
```

In separate terminals:

```powershell
kubectl port-forward service/locust 8090:8089 -n stockflow
```

```powershell
kubectl get hpa -n stockflow -w
```

Open http://localhost:8090 to run a controlled load test. Stop the test after collecting evidence and observe scale-down.

A previously recorded product-service test produced 15,948 requests, zero failures, 168.27 ms mean response time, 450 ms p95 latency and scaling from one to five replicas. This was a local single-node, read-only workload, not a production capacity benchmark. See [HPA results](results/load-testing/hpa-results.txt).

## Monitoring and observability

For a fresh namespace, create the monitoring configuration and deploy the components:

```powershell
kubectl create configmap prometheus-config --from-file=prometheus.yml=monitoring/prometheus.yml -n stockflow
kubectl create configmap grafana-datasource --from-file=datasource.yaml=monitoring/grafana-datasource.yaml -n stockflow
kubectl apply -f k8s/prometheus.yaml
kubectl apply -f k8s/grafana.yaml
```

Run in separate terminals:

```powershell
kubectl port-forward service/prometheus 9091:9090 -n stockflow
```

```powershell
kubectl port-forward service/grafana 3001:3000 -n stockflow
```

Check Prometheus at http://localhost:9091/targets and Grafana at http://localhost:3001. Import [the dashboard JSON](monitoring/stockflow-grafana-dashboard.json) and select the configured Prometheus datasource. The dashboard tracks availability, request rates, errors, latency and resource utilization. Historical Prometheus metrics may be lost when its pod storage is recreated.

## CI/CD and release integrity

The [GitHub Actions workflow](.github/workflows/ci.yml) validates Python syntax and Compose configuration, builds five application images, starts an isolated test environment, verifies readiness and database state, and runs integration tests. Successful runs export a compressed image archive and SHA-256 checksum.

Download `stockflow-release` from the successful workflow corresponding to the desired commit. Extract it to the repository's `release/` directory. It must contain `stockflow-images.tar.gz`, `commit-sha.txt` and `SHA256SUMS.txt`.

```powershell
Get-Content .\release\commit-sha.txt
git rev-parse HEAD
$manifest = (tar -xOf .\release\stockflow-images.tar.gz manifest.json | Out-String) | ConvertFrom-Json
$tags = @($manifest | ForEach-Object { $_.RepoTags })
$tags
$expected = @('stockflow-product:1.0','stockflow-inventory:1.0','stockflow-order:1.0','stockflow-ml:1.0','stockflow-frontend:1.0')
if (Compare-Object ($expected | Sort-Object) ($tags | Sort-Object)) { throw 'Release image tags do not match expected five images' }
.\scripts\deploy.ps1
```

Confirm the intended commit before deployment. The script verifies the checksum, loads images, tags them with the release commit and performs Kubernetes rollouts. This is artifact-based continuous delivery with a manually initiated local deployment, not unattended production deployment.

## MLOps workflow

The committed ML artifacts enable the application to run without retraining. For optional local retraining, create a Python virtual environment, install the ML dependencies and make the seeded Kubernetes database available at the host and port expected by `ml/extract_data.py` (recorded setup: localhost:5433). Keep the PostgreSQL port-forward running in a separate terminal.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ml/requirements.txt
```

```powershell
kubectl port-forward service/postgres 5433:5432 -n stockflow
```

In the main terminal:

```powershell
.\.venv\Scripts\python.exe ml/run_pipeline.py
```

The pipeline executes extraction, EDA, preprocessing, training, forecasting, recommendations and validation. It saves a timestamped run with artifacts, hashes and a manifest. A recorded run took 70.22 seconds and passed 15 technical checks with two model-quality warnings.

Review the validation results before using `scripts/deploy_ml.ps1`. For the recorded demonstration model, promotion with quality warnings requires the explicit `-AllowQualityWarnings` switch. Do not treat passing technical validation as proof of predictive accuracy. This pipeline is manually triggered; scheduled retraining and drift-based promotion are not implemented.

## Evidence and reproducibility

- [Deployment records](results/deployment/)
- [Load-testing results](results/load-testing/)
- [ML evaluation outputs](ml/results/)
- [CI workflow history](https://github.com/ridhii-singhh/StockFlow-AI/actions)

Additional final screenshots should be placed in `results/final-evidence/screenshots/` after reviewing them for credentials and other private information.

## Limitations and future work

- Synthetic data and a fixed historical forecast horizon limit real-world generalization.
- Sparse SKU-level demand produces weak individual prediction accuracy despite a close aggregate backtest.
- Shared PostgreSQL, local single-node Kubernetes and limited load-test coverage are PoC constraints.
- Recommendations are decision support, not automated procurement.
- Production authentication, TLS, high availability, durable monitoring, scheduled retraining and drift monitoring require further work.
- Fresh-clone Kubernetes bootstrap and dependency reproducibility should be independently verified on another machine.

## Team

Digital Transformation-I — Group 6. Add the verified names, institutional identifiers and actual individual contributions before submission.
