"""WebSocket router for real-time job progress updates."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_async_session, get_redis
from src.db.models.job import JobStatus
from src.repositories.job_repo import JobRepository
from src.worker.events import channel_for

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websockets"])

# Close code used when the requested job does not exist.
WS_NOT_FOUND_CODE = 4004


@router.websocket("/ws/jobs/{job_id}")
async def job_websocket(
    websocket: WebSocket,
    job_id: str,
    session: AsyncSession = Depends(get_async_session),
    redis_client=Depends(get_redis),
) -> None:
    """Stream job events to the connected WebSocket client.

    On connect the current job snapshot is sent immediately.
    Subsequent events are forwarded from the Redis pub/sub channel
    ``job:{job_id}:events``.
    """
    repo = JobRepository(session)
    job = await repo.get(job_id)
    if job is None:
        await websocket.close(code=WS_NOT_FOUND_CODE)
        return

    await websocket.accept()

    # Send the current state as the initial snapshot.
    snapshot: dict[str, Any] = {
        "event": "snapshot",
        "job_id": job_id,
        "status": job.status.value if hasattr(job.status, "value") else job.status,
        "progress": job.progress,
        "result_summary": job.result_summary,
        "error_message": job.error_message,
    }
    await websocket.send_text(json.dumps(snapshot))

    terminal = {JobStatus.DONE.value, JobStatus.FAILED.value, JobStatus.CANCELLED.value}
    if (job.status.value if hasattr(job.status, "value") else job.status) in terminal:
        await websocket.close()
        return

    channel = channel_for(job_id)

    # Subscribe to Redis pub/sub and forward messages.
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(channel)

    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            data = message.get("data", "")
            await websocket.send_text(data if isinstance(data, str) else data.decode())
    except WebSocketDisconnect:
        logger.debug("WebSocket client disconnected from job %s", job_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning("WebSocket error for job %s: %s", job_id, exc)
    finally:
        try:
            await pubsub.unsubscribe(channel)
            await pubsub.close()
        except Exception:  # noqa: BLE001
            pass
