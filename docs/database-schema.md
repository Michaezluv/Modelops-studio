# Database schema

PostgreSQL is the system of record. Alembic revision `001_initial` creates the tables from SQLAlchemy models.

## Identity and tenancy

- `users` — email, password hash, platform admin flag
- `organisations`, `organisation_members`
- `workspaces`, `workspace_members`
- `projects`, `project_permissions`
- `activity_events`, `audit_logs`
- `platform_settings`

## Data and validation

- `datasets`, `dataset_versions` — versioned CSV artefacts, schema, profile, target/features/split
- `validation_rule_sets`, `validation_reports`

## Training and registry

- `training_jobs` — queued/running/succeeded/failed with retry counters
- `experiments` — measured metrics, MLflow run ids, evaluation payloads
- `registered_models`, `model_versions` — stage: Development, Staging, Production, Archived

## Serving and operations

- `deployments`, `api_keys`, `prediction_logs`
- `drift_reports`
- `retraining_jobs`, `retraining_schedules`

Workspace isolation is enforced by joining projects to workspace membership before any dataset, experiment, or deployment is returned.
