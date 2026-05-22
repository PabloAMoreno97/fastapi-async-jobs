"""Celery task that processes uploaded CSV/XLSX files."""
from __future__ import annotations

import logging
from typing import Any

import redis

from src.core.config import get_settings
from src.db.models.job import JobStatus
from src.db.sync_session import session_scope
from src.processing.analyzer import analyze_file
from src.repositories.job_repo import sync_get_job, sync_update_job
from src.worker.celery_app import celery_app
from src.worker.events import publish_event

logger = logging.getLogger(__name__)


def _build_redis_client() -> Any:
    """Build a sync Redis client. Overridden in tests via ``celery_app`` conf."""
    override = celery_app.conf.get("redis_client_factory")
    if override is not None:
        return override()
    settings = get_settings()
    return redis.from_url(settings.redis_url)


@celery_app.task(name="process_file_job", bind=True)
def process_file_job(self, job_id: str, file_path: str, file_type: str) -> dict[str, Any]:
    """Process a single uploaded file and update its Job row.

    Publishes progress and lifecycle events to Redis pub/sub so that any
    connected WebSocket client can stream updates in real time.
    """
    redis_client = _build_redis_client()

    def emit(event_name: str, *, status: str, progress: int, **extra: Any) -> None:
        publish_event(
            redis_client,
            job_id,
            {"event": event_name, "status": status, "progress": progress, **extra},
        )

    try:
        # Mark as running.
        with session_scope() as session:
            job = sync_get_job(session, job_id)
            if job is None:
                logger.warning("Job %s not found; aborting task", job_id)
                return {"job_id": job_id, "status": "not_found"}
            current_status = (
                job.status.value if isinstance(job.status, JobStatus) else job.status
            )
            if current_status == JobStatus.CANCELLED.value:
                emit("cancelled", status=JobStatus.CANCELLED.value, progress=job.progress)
                return {"job_id": job_id, "status": JobStatus.CANCELLED.value}
            sync_update_job(session, job, status=JobStatus.RUNNING, progress=10)

        emit("status_changed", status=JobStatus.RUNNING.value, progress=10, message="Reading file")

        # Analyze the file (CPU work).
        emit("progress", status=JobStatus.RUNNING.value, progress=50, message="Analyzing data")
        summary = analyze_file(file_path, file_type)

        # Persist the result.
        emit("progress", status=JobStatus.RUNNING.value, progress=90, message="Saving result")
        with session_scope() as session:
            job = sync_get_job(session, job_id)
            if job is None:
                return {"job_id": job_id, "status": "not_found"}
            sync_update_job(
                session,
                job,
                status=JobStatus.DONE,
                progress=100,
                result_summary=summary,
            )

        emit(
            "completed",
            status=JobStatus.DONE.value,
            progress=100,
            result_summary=summary,
            message="Processing complete",
        )
        return {"job_id": job_id, "status": JobStatus.DONE.value, "summary": summary}

    except Exception as exc:  # noqa: BLE001 - we want to catch everything here.
        logger.exception("Job %s failed", job_id)
        try:
            with session_scope() as session:
                job = sync_get_job(session, job_id)
                if job is not None:
                    sync_update_job(
                        session,
                        job,
                        status=JobStatus.FAILED,
                        progress=0,
                        error_message=str(exc),
                    )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to record failure state for job %s", job_id)

        try:
            emit(
                "failed",
                status=JobStatus.FAILED.value,
                progress=0,
                error_message=str(exc),
                message="Processing failed",
            )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to publish failure event for job %s", job_id)

        return {"job_id": job_id, "status": JobStatus.FAILED.value, "error": str(exc)}
