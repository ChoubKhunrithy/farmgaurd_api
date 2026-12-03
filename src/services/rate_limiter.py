"""Minimal in-memory sliding-window limiter (single process). Use a proxy/Redis limiter in production."""
from __future__ import annotations

import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, max_calls: int, window_seconds: float, now=time.monotonic):
        self.max, self.window, self._now = max_calls, window_seconds, now
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        t = self._now()
        q = self._hits[key]
        while q and q[0] <= t - self.window:
            q.popleft()
        if len(q) >= self.max:
            return False
        q.append(t)
        return True
