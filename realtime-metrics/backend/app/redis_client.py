from __future__ import annotations

from typing import Optional

from redis.asyncio import Redis

from .config import get_settings


_redis: Optional[Redis] = None


async def init_redis() -> Redis:
    global _redis
    if _redis is None:
        settings = get_settings()
        _redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        try:
            await _redis.ping()
        except Exception:
            # Allow startup even if Redis is not immediately available
            pass
    return _redis


def get_redis() -> Redis:
    if _redis is None:
        raise RuntimeError("Redis is not initialized")
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.close()
        _redis = None

