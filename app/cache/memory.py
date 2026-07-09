"""An in-process, TTL-respecting cache. The default when Redis isn't configured."""

from __future__ import annotations

import time
from typing import Any


class InMemoryCache:
    """A plain dict cache with per-key expiry, good enough for one process."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at < time.monotonic():
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        self._store[key] = (time.monotonic() + ttl_seconds, value)

    def ping(self) -> None:
        return None
