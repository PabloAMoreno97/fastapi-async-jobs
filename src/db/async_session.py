"""Async SQLAlchemy engine and session factory for the FastAPI app."""
from __future__ import annotations

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.core.config import get_settings


def _build_engine():
    settings = get_settings()
    return create_async_engine(
        settings.database_url_async,
        pool_pre_ping=True,
        future=True,
    )


_engine = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine():
    """Lazy global async engine accessor."""
    global _engine
    if _engine is None:
        _engine = _build_engine()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Lazy global async session factory accessor."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            expire_on_commit=False,
            class_=AsyncSession,
        )
    return _session_factory


def set_engine_for_testing(engine, session_factory: async_sessionmaker[AsyncSession]) -> None:
    """Override the engine/session factory (used by the test suite)."""
    global _engine, _session_factory
    _engine = engine
    _session_factory = session_factory


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async session."""
    factory = get_session_factory()
    async with factory() as session:
        yield session
