"""Sliding-window rate limiting, shared by all API processes through Redis.

A plain counter that resets every minute lets a client send twice the limit around the reset. This
keeps two counters, the current and the previous minute, and weights the previous one by how much of
it still overlaps the last 60 seconds. It costs two small keys per client.
"""

import logging
import math
import time
from typing import Any

from redis.exceptions import RedisError

from app.errors import RateLimitedError
from app.redis import get_redis

logger = logging.getLogger(__name__)
WINDOW_SECONDS = 60

# Lua runs atomically in Redis, so concurrent requests cannot both take the last slot.
_SCRIPT = """
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local previous = tonumber(redis.call('GET', KEYS[2]) or '0')
if previous * tonumber(ARGV[1]) + current >= tonumber(ARGV[2]) then
  return 0
end
redis.call('INCR', KEYS[1])
redis.call('EXPIRE', KEYS[1], ARGV[3])
return 1
"""


def check_rate_limit(scope: str, client: str, limit: int, now: float | None = None) -> None:
    """Raise ``RateLimitedError`` if over the limit. If Redis is down, allow the request."""
    now = time.time() if now is None else now
    window = int(now // WINDOW_SECONDS)
    elapsed = now - window * WINDOW_SECONDS
    prefix = f"ctip:rate:{scope}:{client}"
    args: list[Any] = [1 - elapsed / WINDOW_SECONDS, limit, WINDOW_SECONDS * 2]
    try:
        allowed = get_redis().eval(
            _SCRIPT, 2, f"{prefix}:{window}", f"{prefix}:{window - 1}", *args
        )
    except RedisError:
        logger.warning("rate limiter unavailable, allowing request")
        return
    if not allowed:
        retry_after = max(1, math.ceil(WINDOW_SECONDS - elapsed))
        raise RateLimitedError(
            f"Too many requests. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )
