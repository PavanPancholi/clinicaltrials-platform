"""Read-through cache for expensive queries.

Every key contains a version number. When an import changes trial data we increment the version, so
all older entries stop being read at once and expire on their own. That avoids tracking (or scanning
for) the individual keys that an import made stale.
"""

import hashlib
import json
import logging
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel
from redis.exceptions import RedisError

from app.config import get_settings
from app.redis import get_redis

logger = logging.getLogger(__name__)
_VERSION_KEY = "ctip:trials:version"


def cached[T: BaseModel](
    name: str, params: dict[str, Any], model: type[T], compute: Callable[[], T]
) -> tuple[T, bool]:
    """Return ``(value, was_cached)``. If Redis is down, compute the value every time."""
    digest = hashlib.sha256(json.dumps(params, sort_keys=True, default=str).encode()).hexdigest()
    redis = get_redis()
    try:
        # Read the version before computing: if an import finishes meanwhile, the result is stored
        # under the old version and is never served.
        version = str(redis.get(_VERSION_KEY) or 0)
        key = f"ctip:cache:{version}:{name}:{digest}"
        if (hit := redis.get(key)) is not None:
            return model.model_validate_json(str(hit)), True
    except RedisError:
        logger.warning("cache unavailable, computing directly", extra={"cache_name": name})
        return compute(), False

    value = compute()
    try:
        redis.set(key, value.model_dump_json(), ex=get_settings().cache_ttl_seconds)
    except RedisError:
        logger.warning("could not store cache entry", extra={"cache_name": name})
    return value, False


def invalidate_trials() -> None:
    try:
        get_redis().incr(_VERSION_KEY)
    except RedisError:
        logger.warning("could not invalidate cache; entries expire by TTL")
