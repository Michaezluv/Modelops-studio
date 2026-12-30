# Architecture

ModelOps Studio is a monorepo with independently deployable services that share the backend Python package.

```
                 ┌──────────────┐
                 │   Frontend   │  Next.js dashboard :3000
                 └──────┬───────┘
                        │ REST + JWT
                 ┌──────▼───────┐         ┌─────────────┐
                 │  Backend API │────────▶│    Redis    │ job queue
                 └──────┬───────┘         └──────┬──────┘
                        │                        │
          ┌─────────────┼────────────┐           │
          ▼             ▼            ▼           ▼
   ┌────────────┐ ┌──────────┐ ┌─────────┐ ┌─────────┐
   │ PostgreSQL │ │  MLflow  │ │ Storage │ │ Worker  │
   └────────────┘ └──────────┘ └─────────┘ └────┬────┘
                                               │ artefacts
                                         ┌─────▼─────┐
                                         │  Serving  │ :8001
                                         └───────────┘
```

## Services

- **Frontend** renders the operator dashboard and talks only to the backend API, except for optional serving docs links.
- **Backend API** owns auth, RBAC, projects, datasets, validation, experiment metadata, registry, deployment records, monitoring, drift, and retraining orchestration.
- **Worker** consumes Redis jobs, trains scikit-learn / XGBoost pipelines, logs to MLflow, and writes measured metrics back to PostgreSQL.
- **Serving** loads joblib pipelines for active deployments, validates input schema, authenticates API keys, rate-limits, and writes prediction logs.
- **MLflow** stores experiment params, metrics, and artefacts.
- **PostgreSQL** stores platform metadata.
- **Object storage** is abstracted (`local` filesystem by default, S3-compatible optional).

## Design constraints

- Tabular ML first; training, metrics, and serving are isolated so other model types can be added later.
- A deployment is shown as `running` only after the serving health endpoint reports the model loaded and ready.
- Validation reports problems and retains records.
- Retraining produces a candidate that requires approval; production is never auto-replaced.
- Drift reports statistical feature and prediction-distribution change. Measured performance drift is not claimed without labels.
