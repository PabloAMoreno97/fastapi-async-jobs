"""Application configuration loaded from environment variables."""
from __future__ import annotations

import tempfile
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for API and worker."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "fastapi-async-jobs"
    log_level: str = "INFO"

    # Postgres
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "async_jobs"
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None

    # Uploads
    upload_dir: str = ""

    # Testing flag (auto-detected by conftest)
    testing: bool = False

    @property
    def effective_upload_dir(self) -> str:
        """Resolve the upload directory, defaulting to a tempdir-based path."""
        if self.upload_dir:
            return self.upload_dir
        return f"{tempfile.gettempdir()}/async-jobs-uploads"

    @property
    def effective_broker_url(self) -> str:
        """Return the Celery broker URL, falling back to REDIS_URL."""
        return self.celery_broker_url or self.redis_url

    @property
    def effective_result_backend(self) -> str:
        """Return the Celery result backend URL, falling back to REDIS_URL."""
        return self.celery_result_backend or self.redis_url

    @property
    def database_url_async(self) -> str:
        """Async SQLAlchemy URL for the FastAPI app."""
        suffix = "" if self.postgres_host in {"localhost", "127.0.0.1"} else "?ssl=false"
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}{suffix}"
        )

    @property
    def database_url_sync(self) -> str:
        """Sync SQLAlchemy URL for the Celery worker and Alembic."""
        suffix = (
            "" if self.postgres_host in {"localhost", "127.0.0.1"} else "?sslmode=disable"
        )
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}{suffix}"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings accessor."""
    return Settings()
