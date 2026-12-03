"""Tiny async TTL cache with per-key locks (prevents duplicate upstream calls)."""
from __future__ import annotations

import asyncio
import time
from typing import Awaitable, Callable, Generic, TypeVar

T = TypeVar("T")


class TTLCache(Generic[T]):
    def __init__(self, ttl_seconds: float, now: Callable[[], float] = time.monotonic):
        self._ttl = ttl_seconds
        self._now = now
        self._data: dict[str, tuple[float, T]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _fresh(self, key: str) -> tuple[bool, T | None]:
        entry = self._data.get(key)
        if entry and entry[0] > self._now():
            return True, entry[1]
        return False, None

    async def get_or_set(self, key: str, factory: Callable[[], Awaitable[T]]) -> T:
        ok, value = self._fresh(key)
        if ok:
            return value  # type: ignore[return-value]
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            ok, value = self._fresh(key)
            if ok:
                return value  # type: ignore[return-value]
            value = await factory()  # failures propagate and are NOT cached
            self._data[key] = (self._now() + self._ttl, value)
            return value
