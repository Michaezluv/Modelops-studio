# Local development

## Compose (recommended)

```bash
cp .env.example .env
python3 scripts/generate_demo_data.py
docker compose up --build
```

## Hybrid local processes

Start Postgres, Redis, and MLflow, then:

```bash
export DATABASE_URL=postgresql+psycopg://modelops:modelops_local_only@localhost:5432/modelops
export REDIS_URL=redis://localhost:6379/0
export STORAGE_LOCAL_ROOT=/tmp/modelops-storage
export MLFLOW_TRACKING_URI=http://localhost:5000
export SERVING_BASE_URL=http://localhost:8001
cd backend
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
python -m app.worker
uvicorn app.serving:app --port 8001
```

Frontend:

```bash
cd frontend
npm install
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```
