# ModelOps Studio — Enterprise Machine Learning Operations Platform

ModelOps Studio is a working end-to-end MLOps platform for tabular machine learning. It covers data ingestion, validation, training, experiment tracking, evaluation, model registry, deployment, prediction, monitoring, drift detection, and retraining.

This repository is a monorepo:

- `frontend/` — Next.js, TypeScript, Tailwind dashboard
- `backend/` — FastAPI API, SQLAlchemy models, Alembic migrations
- `worker/` — background training and retraining jobs
- `serving/` — FastAPI model serving with API keys, rate limiting, and prediction logs
- `mlflow/` — MLflow tracking server image
- `docs/` — architecture, schema, API, and operating guides

## Demo credentials (local only)

These defaults are for local development only. They are documented here and in `.env.example`. Change them before any shared deployment.

- Email: `demo@modelops.local`
- Password: `DemoPass123!` (`DEMO_PASSWORD` in `.env.example`)

The seed script creates a demo organisation, workspace, project (`Synthetic Churn Classifier`), and two clearly identified synthetic datasets:

- `synthetic_churn_baseline` from `data/demo/synthetic_churn_train.csv`
- `synthetic_churn_drifted` from `data/demo/synthetic_churn_drifted.csv`

## Run locally with Docker Compose

```bash
cp .env.example .env
python3 scripts/generate_demo_data.py
docker compose up --build
```

Then open:

- Dashboard: http://localhost:3000
- API docs: http://localhost:8000/docs
- Serving docs: http://localhost:8001/docs
- MLflow: http://localhost:5000

Demo workflow after login:

1. Open **Projects** and select `Synthetic Churn Classifier`.
2. Open **Datasets**, inspect the baseline dataset, and run validation.
3. Open **Experiments** and train at least two classifiers (for example Random Forest and XGBoost).
4. Compare metrics, select a model, and register it.
5. Promote to Production only after validation has passed.
6. Deploy, wait until status is `running` (serving health must succeed), then predict.
7. Review prediction logs and **Monitoring**.
8. Run **Drift Detection** with the baseline dataset as reference and the drifted dataset as current.
9. Optionally start a retraining job. Production is never replaced automatically.

## Local processes without Compose

See `docs/local-development.md`.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
PYTHONPATH=. pytest -q
```

## Documentation

- [Architecture](docs/architecture.md)
- [Database schema](docs/database-schema.md)
- [API](docs/api.md)
- [Install](docs/install.md)
- [Local development](docs/local-development.md)
- [Deployment](docs/deployment.md)
- [Testing](docs/testing.md)
- [Monitoring](docs/monitoring.md)
- [Lifecycle](docs/lifecycle.md)
- [CI/CD](docs/ci-cd.md)
- [Troubleshooting](docs/troubleshooting.md)

## Security notes

Passwords are hashed. Authorization is enforced on the API with workspace isolation. Uploads accept CSV only. Secrets come from environment variables. User-supplied code and uploaded scripts are never executed. Artefacts and datasets are served only through authorized APIs.
