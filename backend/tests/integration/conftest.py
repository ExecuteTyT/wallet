"""Integration test fixtures: a real Postgres connection, per-test rollback.

These tests run only when a Postgres DB is reachable via `POSTGRES_DSN`. CI sets
that up via the `services.postgres` job step.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from hisab.config import get_settings
from hisab.db import reset_engine
from hisab.deps import current_init_data
from hisab.main import app
from hisab.redis import reset_redis
from hisab.security.init_data import InitData, TelegramUser


def _require_db() -> str:
    dsn = os.getenv("POSTGRES_DSN")
    if not dsn:
        pytest.skip("POSTGRES_DSN not set; skipping integration tests")
    # Force test env so the app engine uses NullPool.
    os.environ.setdefault("APP_ENV", "test")
    get_settings.cache_clear()
    return dsn


@pytest_asyncio.fixture
async def db_engine():
    dsn = _require_db()
    reset_engine()
    reset_redis()
    from sqlalchemy.pool import NullPool

    engine = create_async_engine(dsn, future=True, poolclass=NullPool)
    yield engine
    await engine.dispose()
    reset_engine()
    reset_redis()


@pytest_asyncio.fixture
async def session_factory(db_engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(bind=db_engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def clean_db(db_engine) -> AsyncIterator[None]:
    """Truncate user data before each test (keeps schema).

    Everything else cascades from `users` (ON DELETE CASCADE), so a single
    TRUNCATE users CASCADE clears the world.
    """
    async with db_engine.begin() as conn:
        await conn.execute(text("TRUNCATE TABLE users CASCADE"))
    # Also flush Redis idempotency keys so webhook tests start clean. Redis
    # may be unavailable in tests that don't need it — suppress.
    import contextlib

    from hisab.redis import get_redis

    redis = get_redis()
    with contextlib.suppress(Exception):
        await redis.flushdb()
    yield


def _fake_init_data(tg_id: int = 100100, first_name: str = "Ali") -> InitData:
    return InitData(
        user=TelegramUser(
            id=tg_id,
            first_name=first_name,
            last_name=None,
            username=None,
            language_code="ru",
            is_premium=False,
        ),
        auth_date=0,
        query_id="test",
        raw={},
    )


@pytest_asyncio.fixture
async def client(clean_db) -> AsyncIterator[AsyncClient]:
    # Override the initData dependency so we don't need real signed payloads.
    app.dependency_overrides[current_init_data] = lambda: _fake_init_data()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.pop(current_init_data, None)


@pytest_asyncio.fixture
async def client_factory(clean_db):
    """Returns a callable that creates a client for a specific tg_id."""
    transport = ASGITransport(app=app)

    def make(tg_id: int, first_name: str = "User") -> AsyncClient:
        app.dependency_overrides[current_init_data] = lambda: _fake_init_data(
            tg_id=tg_id, first_name=first_name
        )
        return AsyncClient(transport=transport, base_url="http://test")

    yield make
    app.dependency_overrides.pop(current_init_data, None)
