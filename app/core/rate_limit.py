from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from app.core.exceptions import RateLimitError


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter for single-instance monolith."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, max_requests: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                raise RateLimitError()
            bucket.append(now)

    def reset(self) -> None:
        """Clear all tracked rate-limit buckets (used in test fixtures)."""
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()
