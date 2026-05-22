"""Pydantic schemas for the Job API."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class JobCreateResponse(BaseModel):
    """Response returned when a job is accepted for processing."""

    job_id: str
    status: str
    ws_url: str


class JobOut(BaseModel):
    """Full job representation."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    type: str
    status: str
    progress: int
    filename: str
    file_path: str
    result_summary: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class JobListResponse(BaseModel):
    """Paginated job list."""

    total: int
    items: list[JobOut]


class JobEvent(BaseModel):
    """Event payload pushed over WebSocket for a job."""

    job_id: str
    event: Literal[
        "snapshot", "status_changed", "progress", "completed", "failed", "cancelled"
    ]
    status: str
    progress: int = 0
    message: str | None = None
    result_summary: dict[str, Any] | None = None
    error_message: str | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
