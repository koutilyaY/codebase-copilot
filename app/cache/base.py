"""The cache interface both implementations satisfy."""

from __future__ import annotations

from typing import Any, Protocol


class Cache(Protocol):
    def get(self, key: str) -> Any | None: ...

    def set(self, key: str, value: Any, ttl_seconds: int) -> None: ...

    def ping(self) -> None:
        """Raise if the cache backend is not actually reachable."""
        ...
