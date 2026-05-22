"""Sync SQLAlchemy engine and session factory for the Celery worker."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.core.config import get_settings


_engine = None
_session_factory: sessionmaker[Session] | None = None


def _build_engine():
    settings = get_settings()
    return create_engine(
        settings.database_url_sync,
        pool_pre_ping=True,
        future=True,
    )


def get_engine():
    """Lazy global sync engine accessor."""
    global _engine
    if _engine is None:
        _engine = _build_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Lazy global sync session factory accessor."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )
    return _session_factory


def set_engine_for_testing(engine, session_factory: sessionmaker[Session]) -> None:
    """Override the engine/session factory (used by the test suite)."""
    global _engine, _session_factory
    _engine = engine
    _session_factory = session_factory


@contextmanager
def session_scope() -> Iterator[Session]:
    """Context-managed sync session that commits/rolls back automatically."""
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
