"""Health check router."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_async_session, get_redis

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def healthcheck(
    session: AsyncSession = Depends(get_async_session),
    redis_client=Depends(get_redis),
) -> dict:
    """Return database and Redis liveness info."""
    db_ok = True
    db_error: str | None = None
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        db_ok = False
        db_error = str(exc)

    redis_ok = True
    redis_error: str | None = None
    try:
        await redis_client.ping()
    except Exception as exc:  # noqa: BLE001
        redis_ok = False
        redis_error = str(exc)

    return {
        "status": "ok" if db_ok and redis_ok else "degraded",
        "database": {"ok": db_ok, "error": db_error},
        "redis": {"ok": redis_ok, "error": redis_error},
    }
