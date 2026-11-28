import time
from collections import defaultdict, deque

import redis.asyncio as aioredis
from fastapi import HTTPException

from app.core.logging import get_logger

logger = get_logger(__name__)


class RateLimiter:
    """Redis-backed fixed-window rate limiter with in-memory fallback."""

    def __init__(self, redis_client: aioredis.Redis | None = None) -> None:
        self.redis = redis_client
        self._memory_windows: dict[str, deque[float]] = defaultdict(deque)

    async def check(self, key: str, *, limit: int, window_seconds: int = 60) -> None:
        """Raise HTTP 429 if key exceeds limit within window_seconds."""
        if self.redis is not None:
            try:
                redis_key = f"rl:{key}"
                count = await self.redis.incr(redis_key)
                if count == 1:
                    await self.redis.expire(redis_key, window_seconds)
                if count > limit:
                    raise HTTPException(
                        status_code=429,
                        detail="Rate limit exceeded. Please try again shortly.",
                    )
                return
            except HTTPException:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.warning("redis_rate_limit_fallback", error=str(exc))

        now = time.monotonic()
        cutoff = now - window_seconds
        dq = self._memory_windows[key]
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded. Please try again shortly.",
            )
        dq.append(now)

    def reset(self) -> None:
        """Clear in-memory rate-limit counters (for tests)."""
        self._memory_windows.clear()
