"""Token bucket rate limiter shared by all public endpoints.

See ``corpus/docs/rate-limiting.md`` for the policy this implements: a
default bucket of 60 tokens refilling at 1 token/second, with stricter
per-endpoint overrides for sensitive operations.
"""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class BucketConfig:
    """Configuration for a single token bucket."""

    capacity: float
    refill_rate_per_second: float


DEFAULT_BUCKET = BucketConfig(capacity=60, refill_rate_per_second=1.0)
ORDER_CREATE_BUCKET = BucketConfig(capacity=20, refill_rate_per_second=1 / 3)
REFRESH_TOKEN_BUCKET = BucketConfig(capacity=5, refill_rate_per_second=1 / 12)


class TokenBucket:
    """A single client's token bucket, refilled lazily on each check.

    The bucket does not run a background refill loop; instead it computes
    how many tokens should have accumulated since the last check whenever
    ``allow`` is called. This keeps the implementation simple and makes it
    trivial to test with a fake clock.
    """

    def __init__(self, config: BucketConfig, clock=time.monotonic) -> None:
        self._config = config
        self._clock = clock
        self._tokens = config.capacity
        self._last_check = clock()

    def _refill(self) -> None:
        now = self._clock()
        elapsed = max(0.0, now - self._last_check)
        self._tokens = min(
            self._config.capacity,
            self._tokens + elapsed * self._config.refill_rate_per_second,
        )
        self._last_check = now

    def allow(self) -> bool:
        """Return True and consume one token if a token is available."""
        self._refill()
        if self._tokens >= 1.0:
            self._tokens -= 1.0
            return True
        return False

    def retry_after_seconds(self) -> float:
        """Seconds until at least one token will be available."""
        self._refill()
        if self._tokens >= 1.0:
            return 0.0
        missing = 1.0 - self._tokens
        return missing / self._config.refill_rate_per_second


class RateLimiter:
    """Per-client rate limiter keyed by account id or IP address."""

    def __init__(self, config: BucketConfig = DEFAULT_BUCKET, clock=time.monotonic) -> None:
        self._config = config
        self._clock = clock
        self._buckets: dict[str, TokenBucket] = {}

    def check(self, client_key: str) -> tuple[bool, float]:
        """Check whether ``client_key`` may proceed.

        Returns a tuple of ``(allowed, retry_after_seconds)``. When
        ``allowed`` is False, ``retry_after_seconds`` is the value that
        should be returned in a ``Retry-After`` header on a 429 response.
        """
        bucket = self._buckets.setdefault(client_key, TokenBucket(self._config, self._clock))
        if bucket.allow():
            return True, 0.0
        return False, bucket.retry_after_seconds()
