"""Repository helpers for the Job table (async + sync flavours)."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from src.db.models.job import Job, JobStatus


# ---------- Async (API) ----------

class JobRepository:
    """Async repository used by FastAPI handlers."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, job: Job) -> Job:
        self._session.add(job)
        await self._session.commit()
        await self._session.refresh(job)
        return job

    async def get(self, job_id: str) -> Job | None:
        result = await self._session.execute(select(Job).where(Job.id == job_id))
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[Job]]:
        stmt = select(Job)
        count_stmt = select(func.count()).select_from(Job)
        if status is not None:
            stmt = stmt.where(Job.status == status)
            count_stmt = count_stmt.where(Job.status == status)
        stmt = stmt.order_by(Job.created_at.desc()).limit(limit).offset(offset)
        total = (await self._session.execute(count_stmt)).scalar_one()
        items = (await self._session.execute(stmt)).scalars().all()
        return int(total), list(items)

    async def delete(self, job: Job) -> None:
        await self._session.delete(job)
        await self._session.commit()

    async def update_status(
        self, job: Job, status: JobStatus, progress: int | None = None
    ) -> Job:
        job.status = status.value
        if progress is not None:
            job.progress = progress
        await self._session.commit()
        await self._session.refresh(job)
        return job


# ---------- Sync (Worker) ----------

def sync_get_job(session: Session, job_id: str) -> Job | None:
    """Fetch a job by id using a sync session."""
    return session.execute(select(Job).where(Job.id == job_id)).scalar_one_or_none()


def sync_update_job(
    session: Session,
    job: Job,
    *,
    status: JobStatus | None = None,
    progress: int | None = None,
    result_summary: dict[str, Any] | None = None,
    error_message: str | None = None,
) -> Job:
    """Update mutable job fields and flush in a sync session."""
    if status is not None:
        job.status = status.value
    if progress is not None:
        job.progress = progress
    if result_summary is not None:
        job.result_summary = result_summary
    if error_message is not None:
        job.error_message = error_message
    session.add(job)
    session.flush()
    return job
