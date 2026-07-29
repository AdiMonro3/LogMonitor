"""Lazy async Redis client.

Redis is optional: when ``REDIS_URL`` is unset the whole app still runs, and the
features that lean on Redis (rate limiting, alert dedup) degrade to permissive
no-ops rather than failing. ``get_redis()`` returns a shared client or ``None``.
"""

from typing import Optional

from redis.asyncio import Redis

from app.core.config import settings

_client: Optional[Redis] = None


def get_redis() -> Optional[Redis]:
    """Return a shared async Redis client, or ``None`` if Redis isn't configured."""
    global _client
    if not settings.REDIS_URL:
        return None
    if _client is None:
        _client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _client


async def close_redis() -> None:
    """Close the shared client (called on app shutdown)."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
