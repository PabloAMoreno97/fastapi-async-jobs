"""Celery application instance shared by API enqueue and worker."""
from __future__ import annotations

from celery import Celery

from src.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "fastapi_async_jobs",
    broker=settings.effective_broker_url,
    backend=settings.effective_result_backend,
    include=["src.worker.tasks.file_processing"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    worker_send_task_events=True,
)
