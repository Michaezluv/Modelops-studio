# Deployment strategy

Each runtime is a container:

| Component | Image | Notes |
| --- | --- | --- |
| Frontend | `frontend/Dockerfile` | Next.js production server on port 3000 |
| Backend | `backend/Dockerfile` | Runs migrations, seed, then Uvicorn on 8000 |
| Worker | `worker/Dockerfile` | Same Python package, `python -m app.worker` |
| Serving | `serving/Dockerfile` | Uvicorn on 8001, shared artefact volume |
| MLflow | `mlflow/Dockerfile` | Tracking server with Postgres backend store |
| Database | `postgres:16-alpine` | Persistent volume |
| Redis | `redis:7-alpine` | Job queue |

## Suggested production layout

1. Managed PostgreSQL with backups.
2. Object storage (`STORAGE_BACKEND=s3`) for datasets and model artefacts.
3. Backend, worker, and serving as separate deployments sharing the artefact store.
4. Frontend behind TLS, with `NEXT_PUBLIC_API_URL` pointing at the public API.
5. MLflow on a private network; the dashboard uses stored experiment metadata rather than exposing MLflow publicly.
6. Secrets from the environment or a secret manager. Do not bake credentials into images.

Promotion to Production remains an explicit registry action after validation requirements pass. Retraining never auto-replaces production.
