"""FastAPI dependency providers (DB session, Redis client)."""
from __future__ import annotations

from typing import AsyncGenerator, Callable

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.db.async_session import get_async_session

# Optional override hooks (used by the test suite).
_redis_factory_override: Callable[[], object] | None = None


def set_async_redis_factory(factory: Callable[[], object] | None) -> None:
    """Override the async Redis client factory (testing hook)."""
    global _redis_factory_override
    _redis_factory_override = factory


async def get_redis() -> AsyncGenerator[object, None]:
    """FastAPI dependency that yields an async Redis client."""
    if _redis_factory_override is not None:
        client = _redis_factory_override()
        try:
            yield client
        finally:
            close = getattr(client, "aclose", None) or getattr(client, "close", None)
            if close is not None:
                try:
                    result = close()
                    if hasattr(result, "__await__"):
                        await result
                except Exception:  # noqa: BLE001
                    pass
        return

    settings = get_settings()
    client = aioredis.from_url(settings.redis_url, decode_responses=True)
    try:
        yield client
    finally:
        try:
            await client.aclose()
        except Exception:  # noqa: BLE001
            pass


__all__ = ["get_async_session", "get_redis", "set_async_redis_factory", "AsyncSession"]
