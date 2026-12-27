"""In-process sliding-window rate limiter for auth and mutating API routes."""

from __future__ import annotations

import math
import time
from collections import deque

MAX_TRACKED_KEYS = 4096


class SlidingWindowRateLimiter:
    """Bounded in-memory sliding-window rate limiter keyed by (bucket, client_ip)."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = {}

    def check(self, bucket: str, client_ip: str, limit: int, window_seconds: float) -> tuple[bool, int]:
        """Record a request if under ``limit`` within ``window_seconds``.

        Returns ``(allowed, retry_after_seconds)``.
        """
        if limit < 1 or window_seconds <= 0:
            return True, 0

        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, client_ip or "unknown")

        timestamps = self._hits.get(key)
        if timestamps is None:
            if len(self._hits) >= MAX_TRACKED_KEYS:
                self._prune(now, window_seconds)
                if len(self._hits) >= MAX_TRACKED_KEYS:
                    oldest_key = next(iter(self._hits))
                    self._hits.pop(oldest_key, None)
            timestamps = deque()
            self._hits[key] = timestamps

        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= limit:
            retry_after = max(1, math.ceil((timestamps[0] + window_seconds) - now))
            return False, retry_after

        timestamps.append(now)
        return True, 0

    def _prune(self, now: float, window_seconds: float) -> None:
        cutoff = now - window_seconds
        empty_keys = [
            key
            for key, queue in self._hits.items()
            if not queue or queue[-1] <= cutoff
        ]
        for key in empty_keys:
            self._hits.pop(key, None)

    def reset(self) -> None:
        """Clear all recorded rate-limit windows (useful for tests)."""
        self._hits.clear()


api_rate_limiter = SlidingWindowRateLimiter()
