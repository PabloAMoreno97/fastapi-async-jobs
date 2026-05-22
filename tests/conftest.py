"""Shared pytest fixtures for unit and integration tests."""
from __future__ import annotations

import io
import os
import tempfile
from typing import AsyncGenerator, Generator
from unittest.mock import MagicMock

import fakeredis
import fakeredis.aioredis
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import StaticPool, create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from src.api.dependencies import set_async_redis_factory
from src.api.main import create_app
from src.db.async_session import set_engine_for_testing as set_async_engine
from src.db.base import Base
from src.db.sync_session import set_engine_for_testing as set_sync_engine
from src.worker.celery_app import celery_app


# ---------------------------------------------------------------------------
# Celery eager mode
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def celery_eager_mode():
    """Run all Celery tasks synchronously in the calling thread."""
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = False  # We catch errors in task body
    yield
    celery_app.conf.task_always_eager = False


# ---------------------------------------------------------------------------
# Shared SQLite in-memory database (async + sync engines on the same file)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def sqlite_db_path(tmp_path_factory) -> str:
    """Return a temp file path used as the shared SQLite database."""
    db_file = tmp_path_factory.mktemp("db") / "test.db"
    return str(db_file)


@pytest_asyncio.fixture
async def async_engine(sqlite_db_path):
    """Async SQLAlchemy engine backed by the shared SQLite file."""
    url = f"sqlite+aiosqlite:///{sqlite_db_path}"
    engine = create_async_engine(
        url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    set_async_engine(engine, async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession))
    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
def sync_engine(sqlite_db_path):
    """Sync SQLAlchemy engine backed by the same shared SQLite file."""
    url = f"sqlite:///{sqlite_db_path}"
    engine = create_engine(
        url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    factory = sessionmaker(engine, autoflush=False, expire_on_commit=False)
    set_sync_engine(engine, factory)
    yield engine

    engine.dispose()


# ---------------------------------------------------------------------------
# Redis fakes
# ---------------------------------------------------------------------------

@pytest.fixture
def fake_redis_sync():
    """Synchronous fakeredis instance for worker tasks."""
    server = fakeredis.FakeServer()
    client = fakeredis.FakeRedis(server=server, decode_responses=True)
    return client


@pytest.fixture
def fake_redis_async(fake_redis_sync):
    """Async fakeredis instance sharing state with the sync fake."""
    server = fake_redis_sync.connection_pool.connection_kwargs.get("server") or fakeredis.FakeServer()
    client = fakeredis.aioredis.FakeRedis(server=server, decode_responses=True)
    return client


@pytest.fixture(autouse=True)
def wire_fake_redis(fake_redis_async, fake_redis_sync):
    """Inject fake Redis into both the API dependency and the Celery task factory."""
    # API dependency
    set_async_redis_factory(lambda: fake_redis_async)

    # Worker redis factory override via celery_app conf
    celery_app.conf["redis_client_factory"] = lambda: fake_redis_sync

    yield

    set_async_redis_factory(None)
    celery_app.conf["redis_client_factory"] = None


# ---------------------------------------------------------------------------
# FastAPI test client
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def async_client(async_engine, sync_engine) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTPX client wired to the FastAPI app with test DB/Redis."""
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


# ---------------------------------------------------------------------------
# File fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def csv_file(tmp_path) -> str:
    """Write a minimal 3-row, 2-column CSV and return its path."""
    path = tmp_path / "sample.csv"
    path.write_text("name,score\nalice,10\nbob,20\ncarol,30\n")
    return str(path)


@pytest.fixture
def xlsx_file(tmp_path) -> str:
    """Write a minimal XLSX file and return its path."""
    import pandas as pd
    path = tmp_path / "sample.xlsx"
    df = pd.DataFrame({"name": ["alice", "bob", "carol"], "score": [10, 20, 30]})
    df.to_excel(str(path), index=False)
    return str(path)


@pytest.fixture
def csv_upload_bytes() -> bytes:
    """Return raw bytes for a small CSV suitable for multipart upload."""
    return b"name,score\nalice,10\nbob,20\ncarol,30\n"


@pytest.fixture
def xlsx_upload_bytes(xlsx_file) -> bytes:
    """Return raw bytes for a small XLSX suitable for multipart upload."""
    with open(xlsx_file, "rb") as fh:
        return fh.read()
