"""Request budget: token bucket (rate + burst) plus a concurrency cap, for every upstream (Yahoo) call."""
from __future__ import annotations

import asyncio
import time
from collections import deque


class Limiter:
    def __init__(self, rate_per_sec: float = 8, burst: int = 16, max_concurrent: int = 6, now=None, sleep=None):
        self.rate, self.burst, self.max_concurrent = rate_per_sec, burst, max_concurrent
        self.now = now or (lambda: time.monotonic() * 1000)
        self.sleep = sleep or (lambda ms: asyncio.sleep(ms / 1000))
        self.tokens = float(burst)
        self.last = self.now()
        self.active = 0
        self.queue: deque = deque()
        self.stats = {"scheduled": 0, "delayedMs": 0, "peakQueue": 0}
        self._draining = False

    def _refill(self):
        t = self.now()
        self.tokens = min(self.burst, self.tokens + ((t - self.last) / 1000) * self.rate)
        self.last = t

    async def schedule(self, fn):
        self.stats["scheduled"] += 1
        t0 = self.now()
        fut = asyncio.get_running_loop().create_future()
        self.queue.append(fut)
        self.stats["peakQueue"] = max(self.stats["peakQueue"], len(self.queue))
        self._kick()
        await fut
        self.stats["delayedMs"] += self.now() - t0
        try:
            return await fn()
        finally:
            self.active -= 1
            self._kick()

    def _kick(self):
        if not self._draining:
            self._draining = True
            asyncio.get_running_loop().create_task(self._drain())

    async def _drain(self):
        try:
            while self.queue:
                if self.active >= self.max_concurrent:
                    break
                self._refill()
                if self.tokens < 1:
                    await self.sleep(int(((1 - self.tokens) / self.rate) * 1000) + 1)
                    continue
                self.tokens -= 1
                self.active += 1
                fut = self.queue.popleft()
                if not fut.done():
                    fut.set_result(None)
                else:
                    self.active -= 1     # caller was cancelled while queued
        finally:
            self._draining = False
            if self.queue and self.active < self.max_concurrent:
                self._kick()
