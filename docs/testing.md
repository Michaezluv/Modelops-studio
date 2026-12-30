# Testing

Backend tests live in `backend/tests`.

```bash
cd backend
pip install -r requirements-dev.txt
PYTHONPATH=. pytest -q
```

Coverage includes:

- registration, login, logout, unauthenticated access
- CSV upload, preview, rejection of non-CSV files
- validation checks and record retention
- workspace isolation
- metric calculation, training artefacts, drift units
- full lifecycle on a clearly identified synthetic dataset
- serving health

Frontend:

```bash
cd frontend
npm install
npm run lint
npm run typecheck
npm run build
```

CI (`.github/workflows/ci.yml`) runs lint, tests, typecheck, production build, and Docker image builds.
