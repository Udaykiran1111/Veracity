"""Collects every provider input in parallel (allSettled semantics: one failing source never hides the others) and builds Evidence."""
import asyncio
import time
from datetime import datetime, UTC

from ..errors import ProviderError
from ..evidence.build import build_evidence
from ..util import g, iso_ms, iso_now, js_num_str


def as_unavailable(e):
    return {"data": None, "status": "unavailable", "provider": "yahoo", "fetchedAt": iso_now(), "asOf": None, "reason": str(e if e is not None else "")[:120]}


class EvidenceService:
    def __init__(self, provider, stock_data, cache, ttl, now=None, peers_timeout_ms=10_000):
        self.provider, self.svc, self.cache, self.ttl = provider, stock_data, cache, ttl
        self.now = now or (lambda: datetime.now(UTC))
        self.peers_timeout_ms = peers_timeout_ms

    async def collect(self, symbol, on_stage=None, signal=None):
        """on_stage({stage,status,durationMs,summary}) fires as each independent group REALLY finishes."""
        on_stage = on_stage or (lambda e: None)
        sym, p, ttl, cache = symbol.upper(), self.provider, self.ttl, self.cache

        def stmt(kind):
            return cache.wrap(f"stmt:{sym}:{kind}:annual", ttl["statements"], lambda: p.get_statements(sym, kind, "annual"))

        async def peers():
            try:
                return await asyncio.wait_for(self.svc.peers_for(sym), timeout=self.peers_timeout_ms / 1000)
            except TimeoutError:
                raise RuntimeError(f"peer lookup timed out after {js_num_str(self.peers_timeout_ms / 1000)}s") from None
        jobs = {
            "stats": lambda: cache.wrap(f"stats:{sym}", ttl["stats"], lambda: p.get_stats(sym)),
            "about": lambda: cache.wrap(f"about:{sym}", ttl["about"], lambda: p.get_about(sym)),
            "fundamentals": lambda: cache.wrap(f"fund:{sym}", ttl["statements"], lambda: p.get_fundamentals(sym)),
            "income": lambda: stmt("income"), "balance": lambda: stmt("balance"), "cashflow": lambda: stmt("cashflow"),
            "chart": lambda: cache.wrap(f"chart:{sym}:1Y", ttl["daily"], lambda: p.get_chart_ohlcv(sym, "1Y")),
            "peers": peers, "news": lambda: self.svc.news_for(sym),
        }
        groups = {"profile": ["about", "fundamentals"], "prices": ["stats", "chart"], "financials": ["income", "balance", "cashflow"], "news": ["news"], "peers": ["peers"]}
        t0v = time.time()
        stats_task = asyncio.ensure_future(jobs["stats"]())
        stats_res = (await asyncio.gather(stats_task, return_exceptions=True))[0]
        if isinstance(stats_res, ProviderError) and stats_res.code == "NOT_FOUND":
            raise stats_res
        if isinstance(stats_res, asyncio.CancelledError):
            raise stats_res
        results = {"stats": stats_res}
        sdata = None if isinstance(stats_res, BaseException) else (stats_res or {}).get("data")
        on_stage({"stage": "validated", "status": "ok" if sdata else "partial", "durationMs": round((time.time() - t0v) * 1000),
                  "summary": {"symbol": sym, "name": (sdata or {}).get("name"), "exchange": (sdata or {}).get("exchange"), "currency": (sdata or {}).get("currency")}})

        def val_of(r, name):
            return None if isinstance(r.get(name), BaseException) else r.get(name)
        summarize = {
            "profile": lambda r: {"sector": g(val_of(r, "about"), "data", "sector"), "industry": g(val_of(r, "about"), "data", "industry"), "hasRatios": bool(g(val_of(r, "fundamentals"), "data"))},
            "prices": lambda r: {"price": g(val_of(r, "stats"), "data", "metrics", "price", "value"), "dailyBars1Y": len(g(val_of(r, "chart"), "points") or [])},
            "financials": lambda r: {"incomeYears": len(g(val_of(r, "income"), "data", "rows") or []), "balanceYears": len(g(val_of(r, "balance"), "data", "rows") or []),
                                     "cashflowYears": len(g(val_of(r, "cashflow"), "data", "rows") or [])},
            "news": lambda r: {"headlines": len(g(val_of(r, "news"), "data", "items") or []),
                               "sources": [f"{x['source']}:{x['count'] if x['ok'] else 'failed'}" for x in (g(val_of(r, "news"), "data", "sources") or [])]},
            "peers": lambda r: {"peers": len(g(val_of(r, "peers"), "data", "peers") or []), "matchLevel": g(val_of(r, "peers"), "data", "matchLevel")},
        }

        def is_good(v):
            return bool(v) and (v.get("status") != "unavailable" if v.get("status") else True)

        async def run_group(stage, names):
            t0 = time.time()
            settled = await asyncio.gather(*[stats_task if n == "stats" else jobs[n]() for n in names], return_exceptions=True)
            for n, r in zip(names, settled, strict=True):
                if isinstance(r, asyncio.CancelledError):
                    raise r
                results[n] = r
            if signal is not None and signal.aborted:
                return
            val = {n: (None if isinstance(r, BaseException) else r) for n, r in zip(names, settled, strict=True)}
            good = [n for n, r in zip(names, settled, strict=True) if not isinstance(r, BaseException) and is_good(r)]
            status = "ok" if len(good) == len(names) else "unavailable" if not good else "partial"
            on_stage({"stage": stage, "status": status, "durationMs": round((time.time() - t0) * 1000), "summary": summarize[stage](val)})
        await asyncio.gather(*[run_group(s, n) for s, n in groups.items()])
        if signal is not None and signal.aborted:
            e = RuntimeError("aborted")
            e.code = "ABORTED"
            raise e

        def env(k):
            r = results.get(k)
            return as_unavailable(r) if isinstance(r, BaseException) or r is None else r
        chart = results.get("chart")
        return build_evidence({
            "symbol": sym, "fetchedAt": iso_ms(self.now().timestamp() * 1000),
            "stats": env("stats"), "about": env("about"), "fundamentals": env("fundamentals"),
            "statements": {"income": env("income"), "balance": env("balance"), "cashflow": env("cashflow")},
            "chart": None if isinstance(chart, BaseException) else chart, "peers": env("peers"), "news": env("news"),
        })
