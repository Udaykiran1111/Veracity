"""Quote Hub: ONE shared poll per symbol regardless of how many clients watch it.
 - symbols are fetched in batched multi-symbol calls (one upstream call per tick)
 - polling interval follows market state (5-10 s open, 30 s pre/post, 5 min closed)
 - errors back off exponentially with jitter; last good quote is kept and flagged stale
 - symbols with no subscribers keep polling only for a short grace period"""
import asyncio
import random as _random
import time

from .. import logger as log
from ..freshness import poll_interval_ms, to_view
from ..util import js_round


class AsyncioTimers:
    def set_timeout(self, fn, ms):
        return asyncio.get_running_loop().call_later(ms / 1000, fn)

    def clear_timeout(self, h):
        if h is not None:
            h.cancel()


class QuoteHub:
    def __init__(self, provider, now=None, timers=None, random=None, grace_ms=30_000, max_symbols=200, batch_size=50, stale_after_ms=120_000, min_delay_ms=250,
                 max_backoff_ms=60_000, poll_multiplier=1):
        self.provider = provider
        self.now = now or (lambda: time.time() * 1000)
        self.timers = timers or AsyncioTimers()
        self.random = random or _random.random
        self.grace_ms, self.max_symbols, self.batch_size, self.stale_after_ms = grace_ms, max_symbols, batch_size, stale_after_ms
        self.min_delay_ms, self.max_backoff_ms, self.poll_multiplier = min_delay_ms, max_backoff_ms, poll_multiplier
        self.subs: dict = {}
        self.state: dict = {}
        self.timer = None
        self.failures = 0
        self.ticking = False
        self.stats = {"ticks": 0, "upstreamCalls": 0, "symbolsFetched": 0, "errors": 0, "emitted": 0}
        self._tasks: set = set()

    def active_symbols(self): return list(self.state.keys())

    def latest(self, symbol):
        st = self.state.get(symbol.upper())
        return st["view"] if st else None

    def subscribe(self, symbols, listener):
        accepted, rejected = [], []
        for raw in symbols:
            sym = raw.upper()
            if sym not in self.state and len(self.state) >= self.max_symbols:
                rejected.append(sym)
                continue
            self.subs.setdefault(sym, set()).add(listener)
            if sym not in self.state:
                self.state[sym] = {"view": None, "lastGoodAt": None, "nextDue": self.now(), "idleSince": None, "notFound": False}
            st = self.state[sym]
            st["idleSince"] = None
            accepted.append(sym)
            if st["view"]:
                listener(st["view"])
        self._schedule(0)

        def unsubscribe():
            for sym in accepted:
                s = self.subs.get(sym)
                if s is None:
                    continue
                s.discard(listener)
                if not s:
                    del self.subs[sym]
                    st = self.state.get(sym)
                    if st:
                        st["idleSince"] = self.now()
        return type("Sub", (), {"unsubscribe": staticmethod(unsubscribe), "rejected": rejected, "accepted": accepted})()

    def _interval(self, view):
        base = (poll_interval_ms(view) if view else 5_000) * self.poll_multiplier
        return js_round(base * (0.9 + self.random() * 0.2))

    def _schedule(self, delay_override=None):
        if self.ticking:
            return
        if self.timer is not None:
            self.timers.clear_timeout(self.timer)
        t = self.now()
        nxt = min((st["nextDue"] for st in self.state.values()), default=float("inf"))
        if nxt == float("inf"):
            self.timer = None
            return
        wait = delay_override if delay_override is not None else max(self.min_delay_ms, nxt - t)
        self.timer = self.timers.set_timeout(self._fire, wait)

    def _fire(self):
        task = asyncio.get_running_loop().create_task(self._tick())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _tick(self):
        self.timer = None
        self.ticking = True
        self.stats["ticks"] += 1
        t = self.now()
        try:
            for sym in [s for s, st in self.state.items() if s not in self.subs and st["idleSince"] is not None and t - st["idleSince"] > self.grace_ms]:
                del self.state[sym]
            due = [s for s, st in self.state.items() if st["nextDue"] <= t]
            for i in range(0, len(due), self.batch_size):
                await self._fetch_batch(due[i:i + self.batch_size])
        finally:
            self.ticking = False
            self._schedule()

    async def _fetch_batch(self, symbols):
        self.stats["upstreamCalls"] += 1
        self.stats["symbolsFetched"] += len(symbols)
        t0 = self.now()
        try:
            rows = await self.provider.quotes(symbols)
            self.failures = 0
        except asyncio.CancelledError:
            raise
        except Exception as err:
            self.failures += 1
            self.stats["errors"] += 1
            backoff = min(self.max_backoff_ms, 2000 * 2 ** (self.failures - 1)) * (0.75 + self.random() * 0.5)
            log.warn("quotehub.error", error=str(err), failures=self.failures, backoffMs=round(backoff), symbols=len(symbols))
            t = self.now()
            for sym in symbols:
                st = self.state.get(sym)
                if not st:
                    continue
                st["nextDue"] = t + backoff
                if st["view"] and not st["view"].get("stale") and st["lastGoodAt"] is not None and t - st["lastGoodAt"] > self.stale_after_ms:
                    st["view"] = {**st["view"], "stale": True, "label": "Data may be outdated"}
                    self._emit(sym, st["view"])
                if not st["view"] and not st["notFound"] and self.failures >= 3:
                    self._emit(sym, {"symbol": sym, "unavailable": True, "reason": "provider_error"})
            return
        fetched_at = self.now()
        seen = set()
        for q in rows:
            sym = q["symbol"].upper()
            st = self.state.get(sym)
            if not st:
                continue
            seen.add(sym)
            view = to_view(q, fetched_at, self.now())
            changed = not st["view"] or any(st["view"].get(k) != view.get(k) for k in ("price", "volume", "state", "quoteTime", "stale"))
            st["view"], st["lastGoodAt"], st["notFound"] = view, self.now(), False
            st["nextDue"] = self.now() + self._interval(view)
            if changed:
                self._emit(sym, view)
        for sym in symbols:
            if sym in seen:
                continue
            st = self.state.get(sym)
            if not st:
                continue
            first = not st["notFound"]
            st["notFound"] = True
            st["nextDue"] = self.now() + 300_000
            if first:
                self._emit(sym, {"symbol": sym, "unavailable": True, "reason": "not_found"})
        log.info("quotehub.batch", symbols=len(symbols), returned=len(rows), ms=self.now() - t0)

    def _emit(self, sym, payload):
        for listener in list(self.subs.get(sym, ())):
            try:
                listener(payload)
                self.stats["emitted"] += 1
            except Exception as e:
                log.warn("quotehub.listener_error", error=str(e))

    def stop(self):
        if self.timer is not None:
            self.timers.clear_timeout(self.timer)
        self.timer = None
