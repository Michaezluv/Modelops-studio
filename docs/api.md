# API

Interactive OpenAPI docs:

- Backend: `http://localhost:8000/docs`
- Serving: `http://localhost:8001/docs`

## Backend REST

| Area | Endpoints |
| --- | --- |
| Auth | `POST /api/auth/register`, `/login`, `/refresh`, `/logout`, `GET /api/auth/me` |
| Tenancy | `GET /api/organisations`, `/api/workspaces` |
| Projects | `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}`, activity, permissions |
| Datasets | `GET /api/datasets`, `POST /api/datasets/upload`, `GET/PATCH /api/datasets/versions/{id}` |
| Validation | `GET/PUT /api/validation/rules/{project_id}`, `POST /api/validation/run/{version_id}` |
| Training | `POST/GET /api/training-jobs`, `GET /api/experiments`, select/compare |
| Registry | `GET /api/registry`, `POST /api/registry/register`, `POST /api/registry/versions/{id}/stage` |
| Deployments | `GET/POST /api/deployments`, health-refreshed status, stop |
| Predictions | playground, batch CSV, history, download |
| Monitoring | `GET /api/monitoring/{deployment_id}` |
| Drift | `POST /api/drift/run`, `GET /api/drift` |
| Retraining | jobs, approve/reject, schedules |
| Overview | `GET /api/overview` |
| Settings | limits, promotion requirements, audit logs |

Authenticated backend routes require `Authorization: Bearer <access_token>`.

## Serving

`POST /v1/deployments/{id}/predict`

Headers: `X-API-Key: <deployment key>`

```json
{
  "features": {
    "tenure_months": 12,
    "monthly_charges": 70.5,
    "support_tickets": 2,
    "contract_type": "month-to-month",
    "internet_service": "fiber",
    "paperless_billing": "yes"
  }
}
```

The serving service rejects missing or unexpected features. It does not reorder or drop columns to force a match.

Health: `GET /health` and `GET /health/deployments/{id}`.
Prometheus metrics: `GET /metrics`.
