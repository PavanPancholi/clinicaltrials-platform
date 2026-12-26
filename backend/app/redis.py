"""The shared Redis client.

The cache and rate limiter treat Redis as optional, so an outage must not make requests hang. The
client's defaults retry a failed command many times with growing pauses; here it fails fast instead.
"""

from functools import lru_cache

from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.config import get_settings


def connect(url: str) -> "Redis":
    return Redis.from_url(
        url,
        decode_responses=True,
        socket_connect_timeout=0.5,
        socket_timeout=0.5,
        retry=Retry(NoBackoff(), retries=1),
    )


@lru_cache
def get_redis() -> "Redis":
    return connect(get_settings().redis_url)
