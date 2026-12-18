"""Bounded in-memory LRU cache with TTL and in-flight de-duplication (single-flight).
Failures and "unavailable" results are NEVER stored. Same semantics as backend/src/services/cache.service.js."""
from __future__ import annotations

import asyncio
import time
from collections import OrderedDict


def is_cacheable(v) -> bool:
    if v is None:
        return False
    if isinstance(v, dict) and (v.get("status") == "unavailable" or v.get("unavailable") is True):
        return False
    if isinstance(v, (list, tuple)) and len(v) == 0:
        return False
    return True


class CacheService:
    def __init__(self, max_entries: int = 2000, now=None):
        self.cache: OrderedDict = OrderedDict()
        self.max_entries = max_entries
        self.now = now or (lambda: time.time() * 1000)
        self.inflight: dict = {}
        self.stats = {"hits": 0, "misses": 0, "evictions": 0, "coalesced": 0}

    def get(self, key):
        item = self.cache.get(key)
        if item is None:
            self.stats["misses"] += 1
            return None
        if self.now() > item[1]:
            del self.cache[key]
            self.stats["misses"] += 1
            return None
        self.cache.move_to_end(key)
        self.stats["hits"] += 1
        return item[0]

    def set(self, key, value, ttl_seconds: float = 1800):
        if value is None:
            return
        self.cache.pop(key, None)
        self.cache[key] = (value, self.now() + ttl_seconds * 1000)
        while len(self.cache) > self.max_entries:
            self.cache.popitem(last=False)
            self.stats["evictions"] += 1

    async def wrap(self, key, ttl_seconds, fn, should_cache=is_cacheable):
        """Cached value or fn(). Concurrent callers share one fn() call. Errors propagate and are not cached."""
        hit = self.get(key)
        if hit is not None:
            return hit
        if key in self.inflight:
            self.stats["coalesced"] += 1
            return await asyncio.shield(self.inflight[key])

        async def run():
            try:
                value = await fn()
                if should_cache(value):
                    self.set(key, value, ttl_seconds)
                return value
            finally:
                self.inflight.pop(key, None)

        task = asyncio.get_running_loop().create_task(run())
        self.inflight[key] = task
        return await asyncio.shield(task)

    def delete(self, key): self.cache.pop(key, None)
    def clear(self): self.cache.clear()
    def size(self): return len(self.cache)

    def get_stats(self):
        total = self.stats["hits"] + self.stats["misses"]
        return {"entries": len(self.cache), "maxEntries": self.max_entries, **self.stats,
                "hitRate": "0%" if total == 0 else f"{self.stats['hits'] / total * 100:.2f}%"}
