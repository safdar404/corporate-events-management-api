"""
Shared pytest fixtures.

Tests run against a fresh in-memory SQLite database (through the async aiosqlite
driver) instead of PostgreSQL, so they are fast and need no database server.
The real ``get_db`` dependency is swapped for one that uses this test database.
"""

import os
import sys

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

# Make the project root importable and point the app at SQLite *before* importing it.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"

import db  # noqa: E402
import main  # noqa: E402

FUTURE_DATE = "2030-06-15T10:00:00Z"


@pytest.fixture
async def client():
    """An HTTP client talking to the app, backed by a brand-new empty database."""
    # StaticPool keeps one connection, so the in-memory database survives between sessions.
    engine = create_async_engine(
        "sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    # SQLite ignores foreign keys unless this is switched on (needed for ON DELETE CASCADE).
    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    async with engine.begin() as conn:
        await conn.run_sync(db.Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    main.app.dependency_overrides[db.get_db] = override_get_db
    transport = ASGITransport(app=main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client

    main.app.dependency_overrides.clear()
    await engine.dispose()


@pytest.fixture
async def auth_headers(client):
    """Register a user, log in and return the Authorization header with the token."""
    await client.post(
        "/auth/register",
        json={"email": "safdar@acme.com", "full_name": "Muhammad Safdar", "password": "StrongPass123"},
    )
    response = await client.post(
        "/auth/login", data={"username": "safdar@acme.com", "password": "StrongPass123"}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def event_payload():
    """A valid request body for creating an event."""
    return {
        "title": "Python Async Workshop",
        "description": "Hands-on asyncio and FastAPI session",
        "event_date": FUTURE_DATE,
        "location": "Conference Room B",
        "max_capacity": 2,
    }


@pytest.fixture
async def created_event(client, auth_headers, event_payload):
    """An event that already exists in the database (returned as JSON)."""
    response = await client.post("/events", json=event_payload, headers=auth_headers)
    assert response.status_code == 201
    return response.json()
