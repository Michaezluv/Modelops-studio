from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.responses import Response

from app.config import get_settings
from app.logging_config import configure_logging
from app.routers import (
    auth,
    datasets,
    deployments,
    drift,
    monitoring,
    orgs,
    overview,
    predictions,
    projects,
    registry,
    retraining,
    settings as settings_router,
    training,
    validation,
)

configure_logging()
settings = get_settings()
limiter = Limiter(key_func=get_remote_address, default_limits=["200/minute"])

app = FastAPI(
    title="ModelOps Studio API",
    description="Enterprise Machine Learning Operations Platform",
    version="1.0.0",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(orgs.router)
app.include_router(projects.router)
app.include_router(datasets.router)
app.include_router(validation.router)
app.include_router(training.router)
app.include_router(registry.router)
app.include_router(deployments.router)
app.include_router(predictions.router)
app.include_router(monitoring.router)
app.include_router(drift.router)
app.include_router(retraining.router)
app.include_router(overview.router)
app.include_router(settings_router.router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "backend"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
