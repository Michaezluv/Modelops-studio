# Install

## Requirements

- Docker Engine and Docker Compose v2
- 4 GB RAM minimum for the full stack
- Optional: Python 3.12 and Node 22 for running services outside containers

## Steps

1. Clone the repository.
2. `cp .env.example .env` and replace `SECRET_KEY` and database passwords for any non-local use.
3. `python3 scripts/generate_demo_data.py`
4. `docker compose up --build`
5. Open http://localhost:3000 and sign in with the local demo credentials from the README.

The backend container runs `alembic upgrade head` and the seed script on start.
