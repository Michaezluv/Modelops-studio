from __future__ import annotations

import json
from typing import Any
from uuid import UUID

import redis

from app.config import get_settings

QUEUE_KEY = "modelops:jobs"


def get_redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url, decode_responses=True)


def enqueue(job_type: str, payload: dict[str, Any]) -> None:
    get_redis().rpush(QUEUE_KEY, json.dumps({"type": job_type, "payload": payload}))


def dequeue(timeout: int = 5) -> dict[str, Any] | None:
    item = get_redis().blpop(QUEUE_KEY, timeout=timeout)
    if not item:
        return None
    return json.loads(item[1])


def enqueue_training(job_id: UUID) -> None:
    enqueue("train", {"job_id": str(job_id)})


def enqueue_retraining(job_id: UUID) -> None:
    enqueue("retrain", {"job_id": str(job_id)})
