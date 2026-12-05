from __future__ import annotations

import json
import os
from typing import Any

from redis import Redis
from redis.exceptions import RedisError


class OptionalRedisCache:
    """Redis cache that degrades safely when Redis is unavailable."""

    def __init__(self) -> None:
        url = os.getenv("REDIS_URL")
        self._client = (
            Redis.from_url(url, decode_responses=True, socket_timeout=0.25)
            if url
            else None
        )

    @property
    def configured(self) -> bool:
        return self._client is not None

    def available(self) -> bool:
        if not self._client:
            return False
        try:
            return bool(self._client.ping())
        except RedisError:
            return False

    def get_json(self, key: str) -> Any | None:
        if not self._client:
            return None
        try:
            value = self._client.get(key)
            return json.loads(value) if value else None
        except (RedisError, json.JSONDecodeError):
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int = 900) -> bool:
        if not self._client:
            return False
        try:
            self._client.setex(
                key, ttl_seconds, json.dumps(value, separators=(",", ":"))
            )
            return True
        except (RedisError, TypeError):
            return False


cache = OptionalRedisCache()
