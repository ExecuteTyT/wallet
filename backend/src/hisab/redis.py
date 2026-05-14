"""Async Redis singleton used for idempotency, rate-limits, dashboard cache."""

from __future__ import annotations

from redis.asyncio import Redis

from hisab.config import get_settings

_redis: Redis | None = None


def get_redis() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None


def reset_redis() -> None:
    """Drop the cached client without awaiting close. Used between tests where
    the previous event loop is already closed."""
    global _redis
    _redis = None
