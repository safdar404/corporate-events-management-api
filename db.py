"""
Database connection and configuration.

This module:
  * loads settings (database URL, JWT secret, ...) from environment variables / a .env file,
  * creates the SQLAlchemy 2.0 *async* engine and session factory,
  * defines the declarative ``Base`` class that every model inherits from,
  * exposes ``get_db`` - a FastAPI dependency that gives each request its own session.
"""

from collections.abc import AsyncGenerator

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase


class Settings(BaseSettings):
    """Application settings read from environment variables (or a local ``.env`` file)."""

    # postgresql+asyncpg = PostgreSQL with the asynchronous asyncpg driver.
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/event_management"

    # JWT configuration (used by the authentication bonus feature).
    # The default is for local development only - always set SECRET_KEY in .env.
    secret_key: str = "dev-only-insecure-secret-key-please-change-me-0123456789"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

# The engine manages the pool of connections to PostgreSQL.
# echo=False keeps the console clean; set it to True to print every SQL statement.
engine = create_async_engine(settings.database_url, echo=False)

# Factory that creates new AsyncSession objects.
# expire_on_commit=False lets us keep using ORM objects after commit (e.g. to return them).
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields a database session for one request.

    The ``async with`` block guarantees the session is closed when the request
    finishes, even if an exception was raised.
    """
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    """Create all tables that do not exist yet (called once at application startup)."""
    # Import models so their tables are registered on Base.metadata before create_all.
    import models  # noqa: F401  (imported for its side effect)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
