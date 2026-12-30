# CI/CD

GitHub Actions workflow: `.github/workflows/ci.yml`

Jobs:

1. **backend** — install, Ruff lint, pytest against Postgres and Redis, coverage summary
2. **frontend** — npm install, lint, TypeScript check, production build
3. **docker** — build backend, worker, serving, frontend, and MLflow images

The workflow validates that the platform can be built and tested. It does not deploy automatically. Use `docs/deployment.md` for environment promotion.

Images are deployment-ready templates: Compose for local/single-host, and the same Dockerfiles for a cluster or PaaS.
