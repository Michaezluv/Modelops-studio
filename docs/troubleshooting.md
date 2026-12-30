# Troubleshooting

## Compose services stay unhealthy

- `docker compose ps` and `docker compose logs backend mlflow postgres`
- Confirm `.env` exists and `DATABASE_URL` uses host `postgres` inside Compose
- MLflow needs the Postgres driver; this repo builds `mlflow/Dockerfile` for that reason

## Training stays queued

- Check `docker compose logs worker`
- Confirm Redis is healthy
- Failed jobs retry up to `max_retries`, then persist `error_message`

## Deployment never becomes running

- The UI shows `running` only when serving health returns ready
- `docker compose logs serving`
- Confirm the artefact exists on the shared storage volume
- Reload: `POST http://localhost:8001/internal/reload`

## Prediction 400 schema errors

The payload must contain exactly the registered feature names. Extra or missing columns are rejected.

## Login fails for the demo user

Seed runs only when `SEED_DEMO=true` and the demo email is absent. Recreate the database volume if you changed `DEMO_PASSWORD` after the first seed.

## Upload rejected

Only `.csv` is accepted. Size and row limits are in Settings / `.env`.
