"""Redis-backed fixed-window rate limiting.

Used to cap log ingestion per API key (default 1000 logs / 60s). A fixed-window
counter (INCRBY + EXPIRE) is atomic, O(1), and needs a single Redis round-trip —
the check runs on every ingest call so cheapness matters. Batch ingests consume
`cost` tokens (one per log), not one per request.

When Redis isn't configured the limiter is bypassed (returns allowed), so the app
runs without Redis in local/dev. If Redis *is* configured but unreachable, the
limiter fails open (allows the request) rather than 500ing the caller — a log
platform must not drop ingestion because its rate-limiter's backing store is down.
"""

import logging
from dataclasses import dataclass
from typing import Optional

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class RateLimitResult:
    allowed: bool
    used: int
    limit: int
    retry_after: int  # seconds until the window resets


async def check_rate_limit(
    redis: Optional[Redis],
    identity: str,
    *,
    cost: int = 1,
    limit: Optional[int] = None,
    window_seconds: Optional[int] = None,
) -> RateLimitResult:
    """Consume ``cost`` tokens for ``identity`` in the current fixed window."""
    limit = limit if limit is not None else settings.RATE_LIMIT_MAX
    window = window_seconds if window_seconds is not None else settings.RATE_LIMIT_WINDOW_SECONDS

    if redis is None:
        return RateLimitResult(allowed=True, used=0, limit=limit, retry_after=0)

    key = f"ratelimit:{identity}"
    try:
        used = await redis.incrby(key, cost)
        if used == cost:
            # First write in this window — set the expiry that defines the window.
            await redis.expire(key, window)
            ttl = window
        else:
            ttl = await redis.ttl(key)
            if ttl < 0:  # key exists but has no expiry (shouldn't happen) — repair it.
                await redis.expire(key, window)
                ttl = window
    except RedisError as exc:
        # Fail open: a rate-limiter outage must not become an ingestion outage.
        logger.warning("rate limit check skipped — Redis unavailable: %s", exc)
        return RateLimitResult(allowed=True, used=0, limit=limit, retry_after=0)

    return RateLimitResult(allowed=used <= limit, used=used, limit=limit, retry_after=ttl)
