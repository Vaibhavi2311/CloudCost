"""Celery application. Eager mode runs tasks inline when Redis is absent."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "cloud_cost_intelligence",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=True,
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    timezone="UTC",
    beat_schedule={
        "daily-account-scan": {
            "task": "app.workers.tasks.scan_all_accounts",
            "schedule": crontab(hour=3, minute=15),
        }
    },
)
