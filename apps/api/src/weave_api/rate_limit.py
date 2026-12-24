"""Simple in-memory per-client sliding-window rate limiter.

Documented limitation: per-process only (R1 single-worker); a multi-worker
deployment needs a shared store (e.g. Redis/Postgres) and authentication.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable

from weave_api.config import Settings


class SlidingWindowRateLimiter:
    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = {}

    def check(self, key: str, limit: int, window_seconds: float) -> tuple[bool, float]:
        """Return (allowed, retry_after_seconds)."""
        if limit <= 0:
            return True, 0.0
        now = self._clock()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._events.get(key)
            if bucket is None:
                bucket = deque()
                self._events[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(0.0, bucket[0] + window_seconds - now)
                return False, retry_after
            bucket.append(now)
            # Opportunistic cleanup of idle buckets to bound memory.
            if len(self._events) > 4096:
                stale = [
                    name
                    for name, entries in self._events.items()
                    if not entries or entries[-1] <= cutoff
                ]
                for name in stale:
                    self._events.pop(name, None)
            return True, 0.0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: float) -> None:
        super().__init__("rate limit exceeded")
        self.retry_after = retry_after


def limit_for_bucket(settings: Settings, bucket: str) -> int:
    if bucket == "nlp":
        if settings.rate_limit_nlp_requests is not None:
            return settings.rate_limit_nlp_requests
        return settings.rate_limit_requests
    if bucket == "simulation":
        if settings.rate_limit_simulation_requests is not None:
            return settings.rate_limit_simulation_requests
        return settings.rate_limit_requests
    return settings.rate_limit_requests


__all__ = [
    "RateLimitExceeded",
    "SlidingWindowRateLimiter",
    "limit_for_bucket",
]
