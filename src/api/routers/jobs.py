"""Jobs HTTP router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_async_session
from src.schemas.job import JobCreateResponse, JobListResponse, JobOut
from src.services.job_service import (
    JobNotDeletableError,
    JobNotFoundError,
    JobService,
    UnsupportedFileTypeError,
)
from src.worker.tasks.file_processing import process_file_job

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=JobCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_async_session),
) -> JobCreateResponse:
    """Accept a file upload and enqueue a processing job."""
    service = JobService(session)
    try:
        job, file_path = await service.create_job(
            filename=file.filename or "upload",
            file_obj=file.file,
        )
    except UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    file_type = (job.filename.rsplit(".", 1)[-1] or "").lower()
    process_file_job.delay(job.id, file_path, file_type)

    return JobCreateResponse(job_id=job.id, status=job.status, ws_url=f"/ws/jobs/{job.id}")


@router.get("", response_model=JobListResponse)
async def list_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_async_session),
) -> JobListResponse:
    """List jobs with optional status filter."""
    service = JobService(session)
    total, items = await service.list_jobs(status=status_filter, limit=limit, offset=offset)
    return JobListResponse(total=total, items=[JobOut.model_validate(j) for j in items])


@router.get("/{job_id}", response_model=JobOut)
async def get_job(
    job_id: str,
    session: AsyncSession = Depends(get_async_session),
) -> JobOut:
    """Fetch a single job by id."""
    service = JobService(session)
    try:
        job = await service.get_job(job_id)
    except JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobOut.model_validate(job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def delete_job(
    job_id: str,
    session: AsyncSession = Depends(get_async_session),
) -> None:
    """Delete a job. Running jobs are cancelled (status → cancelled); all other terminal states are hard-deleted."""
    service = JobService(session)
    try:
        await service.cancel_or_delete_job(job_id)
    except JobNotFoundError:
        raise HTTPException(status_code=404, detail="Job not found")
    except JobNotDeletableError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
