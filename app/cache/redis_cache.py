"""An optional Redis-backed cache, only ever constructed when REDIS_URL is set.

Uses ``pickle`` for value serialization since cached values are internal
dataclasses (``Passage`` objects), not externally-facing data, and this
cache is never used to store or transmit anything untrusted.
"""

from __future__ import annotations

import pickle
from typing import Any

import redis


class RedisCache:
    """Thin wrapper around a ``redis-py`` client implementing the Cache protocol."""

    def __init__(self, url: str) -> None:
        self._client = redis.Redis.from_url(url)

    def ping(self) -> None:
        self._client.ping()

    def get(self, key: str) -> Any | None:
        raw = self._client.get(key)
        if raw is None:
            return None
        return pickle.loads(raw)

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._client.set(key, pickle.dumps(value), ex=ttl_seconds)
