"""Retrieval result caching, behind an interface with an in-memory fallback.

Redis is entirely optional: ``get_cache`` returns a ``RedisCache`` only when
``REDIS_URL`` is configured *and* the connection actually works at startup;
otherwise (no URL, package unavailable, or Redis unreachable) it falls back
to ``InMemoryCache`` so nothing about running or testing this service ever
requires a Redis instance.
"""

from __future__ import annotations

import logging

from app.cache.base import Cache
from app.cache.memory import InMemoryCache
from app.config import Settings

__all__ = ["Cache", "InMemoryCache", "get_cache"]

logger = logging.getLogger(__name__)

_CACHE_SINGLETON: Cache | None = None


def get_cache(settings: Settings) -> Cache:
    """Return the process-wide cache instance, building it on first use."""
    global _CACHE_SINGLETON
    if _CACHE_SINGLETON is not None:
        return _CACHE_SINGLETON

    if settings.redis_url:
        try:
            from app.cache.redis_cache import RedisCache

            cache: Cache = RedisCache(settings.redis_url)
            cache.ping()
        except Exception:
            logger.warning(
                "REDIS_URL is set but Redis is unreachable; falling back to "
                "the in-memory cache",
                exc_info=True,
            )
            cache = InMemoryCache()
    else:
        cache = InMemoryCache()

    _CACHE_SINGLETON = cache
    return cache


def reset_cache_for_testing() -> None:
    """Clear the cached singleton; used by tests to isolate cache state."""
    global _CACHE_SINGLETON
    _CACHE_SINGLETON = None
