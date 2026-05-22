"""Business logic for job lifecycle: create, list, get, delete."""
from __future__ import annotations

import os
import uuid
from typing import BinaryIO

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.db.models.job import Job, JobStatus
from src.repositories.job_repo import JobRepository

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


class UnsupportedFileTypeError(ValueError):
    """Raised when an upload has an unsupported extension."""


class JobNotFoundError(LookupError):
    """Raised when a job cannot be located."""


class JobNotDeletableError(RuntimeError):
    """Raised when trying to delete a job that is currently running."""


class JobService:
    """High-level operations on jobs."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = JobRepository(session)

    async def create_job(
        self,
        *,
        filename: str,
        file_obj: BinaryIO,
    ) -> tuple[Job, str]:
        """Persist an upload to disk and create a pending job row.

        Returns the created Job and the on-disk file path.
        """
        ext = os.path.splitext(filename)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise UnsupportedFileTypeError(
                f"Unsupported file extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}"
            )

        settings = get_settings()
        upload_dir = settings.effective_upload_dir
        os.makedirs(upload_dir, exist_ok=True)

        job_id = str(uuid.uuid4())
        file_path = os.path.join(upload_dir, f"{job_id}{ext}")
        with open(file_path, "wb") as fh:
            while True:
                chunk = file_obj.read(1024 * 1024)
                if not chunk:
                    break
                fh.write(chunk)

        job = Job(
            id=job_id,
            type="file_processing",
            status=JobStatus.PENDING.value,
            progress=0,
            filename=filename,
            file_path=file_path,
        )
        await self._repo.add(job)
        return job, file_path

    async def get_job(self, job_id: str) -> Job:
        job = await self._repo.get(job_id)
        if job is None:
            raise JobNotFoundError(job_id)
        return job

    async def list_jobs(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[int, list[Job]]:
        return await self._repo.list(status=status, limit=limit, offset=offset)

    async def cancel_or_delete_job(self, job_id: str) -> None:
        """Delete a job row if it is in a deletable state.

        - pending / done / failed / cancelled -> deleted
        - running -> marked as cancelled (worker should check)
        """
        job = await self._repo.get(job_id)
        if job is None:
            raise JobNotFoundError(job_id)
        current = job.status.value if isinstance(job.status, JobStatus) else job.status
        if current in {
            JobStatus.PENDING.value,
            JobStatus.DONE.value,
            JobStatus.FAILED.value,
            JobStatus.CANCELLED.value,
        }:
            await self._repo.delete(job)
            return
        if current == JobStatus.RUNNING.value:
            await self._repo.update_status(job, JobStatus.CANCELLED)
            return
        raise JobNotDeletableError(f"Job in status '{current}' cannot be deleted")
