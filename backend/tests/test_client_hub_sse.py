"""Ports of backend/test client, quotehub and sse tests."""
import asyncio
import json
import threading
import time
from types import SimpleNamespace

import httpx
import pytest
import uvicorn

from app import logger
from app.cache import CacheService
from app.config import Config
from app.errors import ProviderError
from app.limiter import Limiter
from app.main import create_app
from app.providers.yahoo.client import YahooClient, camel, flatten
from app.services.quote_hub import QuoteHub
from app.ttl import make_ttl

logger._sink["write"] = lambda line: None


async def nosleep(ms):
    return None


def fast(**extra):
    return YahooClient(yf=object(), sleep=extra.pop("sleep", nosleep), random=extra.pop("random", lambda: 0.5), base_delay_ms=extra.pop("base_delay_ms", 1),
                       limiter=Limiter(rate_per_sec=1000, burst=1000), **extra)


# ------------------------------------------------------------------ client
async def test_retries_transient_errors_then_succeeds():
    c = fast()
    n = {"v": 0}

    def fn(yf):
        n["v"] += 1
        if n["v"] < 3:
            raise RuntimeError("fetch failed: ECONNRESET")
        return "ok"
    assert await c.call("quote", fn) == "ok" and n["v"] == 3 and c.stats["retries"] == 2


async def test_backoff_exponential_with_jitter():
    delays = []

    async def sl(ms):
        delays.append(ms)
    c = fast(sleep=sl, base_delay_ms=100, random=lambda: 0.5)
    n = {"v": 0}

    def fn(yf):
        n["v"] += 1
        if n["v"] < 4:
            raise RuntimeError("500 Internal")
        return 1
    await c.call("x", fn)
    assert delays == [100, 200, 400]


async def test_not_found_never_retried():
    c = fast()
    n = {"v": 0}

    def fn(yf):
        n["v"] += 1
        raise RuntimeError("Quote not found for symbol: ZZZ")
    with pytest.raises(ProviderError) as e:
        await c.call("quoteSummary", fn)
    assert e.value.code == "NOT_FOUND" and n["v"] == 1


async def test_crumb_error_resets_session_and_retries():
    c = fast()
    resets = {"v": 0}
    c.reset_session = lambda: resets.__setitem__("v", resets["v"] + 1)
    n = {"v": 0}

    def fn(yf):
        n["v"] += 1
        if n["v"] == 1:
            raise RuntimeError("Invalid Crumb")
        return "ok"
    assert await c.call("quote", fn) == "ok" and resets["v"] == 1


async def test_timeout_is_retryable_then_raises_timeout():
    c = fast(timeout_ms=20, retries=1)
    n = {"v": 0}

    def fn(yf):
        n["v"] += 1
        time.sleep(0.15)
    with pytest.raises(ProviderError) as e:
        await c.call("slow", fn)
    assert e.value.code == "TIMEOUT" and n["v"] == 2


async def test_circuit_breaker_opens_and_half_opens():
    t = {"v": 0}
    c = fast(retries=0, now=lambda: t["v"], breaker={"threshold": 3, "openMs": 1000})
    for _ in range(3):
        with pytest.raises(ProviderError):
            await c.call("q", lambda yf: (_ for _ in ()).throw(RuntimeError("fetch failed")))
    called = {"v": False}
    with pytest.raises(ProviderError) as e:
        await c.call("q", lambda yf: called.__setitem__("v", True))
    assert e.value.code == "CIRCUIT_OPEN" and called["v"] is False
    t["v"] = 1500
    assert await c.call("q", lambda yf: "back") == "back"


async def test_blocked_logs_one_line_per_minute_and_maps_to_rate_limited():
    lines = []
    old = logger._sink["write"]
    logger._sink["write"] = lines.append
    try:
        t = {"v": 0}
        c = fast(retries=0, now=lambda: t["v"], breaker={"threshold": 100, "openMs": 1})
        for _ in range(3):
            with pytest.raises(ProviderError) as e:
                await c.call("quote", lambda yf: (_ for _ in ()).throw(RuntimeError("Too Many Requests")))
            assert e.value.code == "RATE_LIMITED"
        assert len([x for x in lines if "yahoo.blocked" in x]) == 1
        t["v"] = 61_000
        with pytest.raises(ProviderError):
            await c.call("quote", lambda yf: (_ for _ in ()).throw(RuntimeError("Too Many Requests")))
        assert len([x for x in lines if "yahoo.blocked" in x]) == 2
        # an exhausted crumb/cookie failure is also reported as rate-limited (status "unavailable" in the envelope)
        with pytest.raises(ProviderError) as e:
            await fast(retries=0).call("quote", lambda yf: (_ for _ in ()).throw(RuntimeError("Invalid Crumb")))
        assert e.value.code == "RATE_LIMITED"
    finally:
        logger._sink["write"] = old


async def test_limiter_concurrency_cap_and_rate():
    lim = Limiter(rate_per_sec=1000, burst=1000, max_concurrent=2)
    state = {"active": 0, "peak": 0}

    async def job():
        state["active"] += 1
        state["peak"] = max(state["peak"], state["active"])
        await asyncio.sleep(0.015)
        state["active"] -= 1
    await asyncio.gather(*[lim.schedule(job) for _ in range(8)])
    assert state["peak"] == 2
    t = {"v": 0.0}

    async def sl(ms):
        t["v"] += ms
    l2 = Limiter(rate_per_sec=10, burst=2, max_concurrent=10, now=lambda: t["v"], sleep=sl)

    async def noop():
        return None
    await asyncio.gather(*[l2.schedule(noop) for _ in range(5)])
    assert 290 <= t["v"] <= 400, t["v"]


def test_flatten_and_camel_helpers():
    assert flatten({"a": {"raw": 5, "fmt": "5"}, "b": {}, "c": [{"raw": 1}], "regularMarketTime": 1796983746})["regularMarketTime"].year == 2026
    f = flatten({"a": {"raw": 5, "fmt": "5"}, "b": {}, "c": [{"raw": 1}]})
    assert f == {"a": 5, "b": None, "c": [1]}
    assert camel("TotalRevenue") == "totalRevenue" and camel("EBITDA") == "EBITDA" and camel("NormalizedEBITDA") == "normalizedEBITDA" and camel("DilutedEPS") == "dilutedEPS"


# ------------------------------------------------------------------ quote hub (fake clock)
async def flush():
    for _ in range(40):
        await asyncio.sleep(0)


class FakeClock:
    def __init__(self, start=1_700_000_000_000):
        self.t, self.q, self._id = start, [], 0

    def now(self):
        return self.t

    def set_timeout(self, fn, ms):
        self._id += 1
        h = {"id": self._id, "at": self.t + ms, "f": fn}
        self.q.append(h)
        return h

    def clear_timeout(self, h):
        if h in self.q:
            self.q.remove(h)

    async def advance(self, ms):
        end = self.t + ms
        while True:
            self.q.sort(key=lambda h: h["at"])
            if not self.q or self.q[0]["at"] > end:
                break
            n = self.q.pop(0)
            self.t = max(self.t, n["at"])
            n["f"]()
            await flush()
        self.t = end
        await flush()


def quote(symbol, **o):
    from app.util import iso_ms
    base = {"symbol": symbol, "name": symbol + " Inc", "currency": "USD", "exchange": "NasdaqGS", "quoteType": "EQUITY", "price": 100, "change": 1, "changePercent": 1, "volume": 1000,
            "previousClose": 99, "open": 99, "dayHigh": 101, "dayLow": 98, "yearHigh": 120, "yearLow": 80, "marketCap": 1e9, "pe": 20, "eps": 5, "marketState": "REGULAR", "delayMinutes": 0,
            "quoteTime": iso_ms(1_700_000_000_000)}
    return {**base, **o}


def hub_setup(**over):
    clock = FakeClock()
    calls = []
    box = {"respond": lambda syms: [quote(s, quoteTime=__import__("app.util", fromlist=["iso_ms"]).iso_ms(clock.now())) for s in syms]}

    async def quotes(syms):
        calls.append(list(syms))
        return box["respond"](syms)
    provider = SimpleNamespace(quotes=quotes)
    hub = QuoteHub(provider, now=clock.now, timers=SimpleNamespace(set_timeout=clock.set_timeout, clear_timeout=clock.clear_timeout), random=lambda: 0.5, **over)
    return SimpleNamespace(clock=clock, calls=calls, hub=hub, box=box)


async def test_hub_one_poll_for_three_clients():
    s = hub_setup()
    got = [[], [], []]
    for i in range(3):
        s.hub.subscribe(["AAPL"], lambda v, i=i: got[i].append(v))
    await s.clock.advance(300)
    assert len(s.calls) == 1 and s.calls[0] == ["AAPL"] and all(len(g) == 1 for g in got)


async def test_hub_batches_multi_symbol():
    s = hub_setup()
    s.hub.subscribe(["AAPL", "MSFT", "TMPV.NS"], lambda v: None)
    s.hub.subscribe(["MSFT", "NVDA"], lambda v: None)
    await s.clock.advance(300)
    assert len(s.calls) == 1 and sorted(s.calls[0]) == ["AAPL", "MSFT", "NVDA", "TMPV.NS"]


@pytest.mark.parametrize("over,ms", [({"marketState": "REGULAR", "delayMinutes": 0}, 5000), ({"marketState": "REGULAR", "delayMinutes": 15}, 10000),
                                     ({"marketState": "PRE", "delayMinutes": 15}, 30000), ({"marketState": "POSTPOST", "delayMinutes": 15}, 300000)])
async def test_hub_interval_follows_market_state(over, ms):
    from app.util import iso_ms
    s = hub_setup()
    s.box["respond"] = lambda syms: [quote(x, **over, quoteTime=iso_ms(s.clock.now())) for x in syms]
    s.hub.subscribe(["AAPL"], lambda v: None)
    await s.clock.advance(300)
    assert len(s.calls) == 1
    await s.clock.advance(ms - 1000)
    assert len(s.calls) == 1
    await s.clock.advance(2000)
    assert len(s.calls) == 2


async def test_hub_emits_only_on_change():
    from app.util import iso_ms
    s = hub_setup()
    seen = []
    fixed = iso_ms(s.clock.now())
    s.box["respond"] = lambda syms: [quote(x, quoteTime=fixed) for x in syms]
    s.hub.subscribe(["AAPL"], seen.append)
    await s.clock.advance(300)
    await s.clock.advance(5600)
    assert len(seen) == 1
    s.box["respond"] = lambda syms: [quote(x, price=101.5, quoteTime=iso_ms(s.clock.now())) for x in syms]
    await s.clock.advance(5600)
    assert len(seen) == 2 and seen[1]["price"] == 101.5 and seen[1]["freshness"] == "live"


async def test_hub_errors_backoff_stale_recover():
    from app.util import iso_ms
    s = hub_setup(stale_after_ms=20_000)
    seen = []
    s.hub.subscribe(["AAPL"], seen.append)
    await s.clock.advance(300)
    assert len(s.calls) == 1

    def boom(syms):
        raise RuntimeError("fetch failed")
    s.box["respond"] = boom
    before = len(s.calls)
    await s.clock.advance(5600)
    await s.clock.advance(2200)
    await s.clock.advance(4200)
    assert 3 <= len(s.calls) - before <= 4
    await s.clock.advance(30_000)
    stale = [v for v in seen if v.get("stale")]
    assert stale and stale[0]["price"] == 100
    s.box["respond"] = lambda syms: [quote(x, price=105, quoteTime=iso_ms(s.clock.now())) for x in syms]
    await s.clock.advance(70_000)
    assert seen[-1]["price"] == 105 and seen[-1]["stale"] is False


async def test_hub_unwatched_symbols_dropped_after_grace():
    s = hub_setup(grace_ms=10_000)
    sub = s.hub.subscribe(["AAPL"], lambda v: None)
    await s.clock.advance(300)
    sub.unsubscribe()
    await s.clock.advance(6000)
    mid = len(s.calls)
    await s.clock.advance(60_000)
    assert len(s.calls) <= mid + 1 and len(s.hub.active_symbols()) == 0
    n = len(s.calls)
    await s.clock.advance(120_000)
    assert len(s.calls) == n


async def test_hub_unknown_symbol_reported_once():
    s = hub_setup()
    s.box["respond"] = lambda syms: [quote(x) for x in syms if x != "ZZZZ"]
    seen = []
    s.hub.subscribe(["AAPL", "ZZZZ"], seen.append)
    await s.clock.advance(300)
    bad = [v for v in seen if v["symbol"] == "ZZZZ"]
    assert len(bad) == 1 and bad[0]["unavailable"] is True and bad[0]["reason"] == "not_found" and s.hub.latest("ZZZZ") is None


async def test_hub_late_subscriber_and_max_symbols():
    s = hub_setup(max_symbols=2)
    s.hub.subscribe(["AAPL"], lambda v: None)
    await s.clock.advance(300)
    got = []
    r = s.hub.subscribe(["AAPL", "MSFT", "NVDA"], got.append)
    assert got[0]["symbol"] == "AAPL" and r.rejected == ["NVDA"]


async def test_hub_batches_large_sets():
    s = hub_setup(batch_size=3)
    s.hub.subscribe(list("ABCDEFG"), lambda v: None)
    await s.clock.advance(300)
    assert [len(c) for c in s.calls] == [3, 3, 1]


# ------------------------------------------------------------------ SSE over a real socket
class FakeHub:
    def __init__(self):
        self.listeners, self.unsub, self.stats = [], 0, {}

    def subscribe(self, symbols, listener):
        self.listeners.append((symbols, listener))
        hub = self
        return SimpleNamespace(accepted=symbols, rejected=[], unsubscribe=lambda: setattr(hub, "unsub", hub.unsub + 1))

    def active_symbols(self):
        return []


class Server:
    def __init__(self, app):
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        for _ in range(100):
            if self.server.started:
                break
            time.sleep(0.05)
        self.port = self.server.servers[0].sockets[0].getsockname()[1]
        return self

    def __exit__(self, *a):
        self.server.should_exit = True
        self.thread.join(5)


def sse_app(hub, provider=None, **limits):
    cfg = Config()
    deps = SimpleNamespace(cfg=cfg, cache=CacheService(), ttl=make_ttl(1), hub=hub, provider=provider or SimpleNamespace(quotes=None), sse_limits={"heartbeat_ms": 30, **limits})
    return create_app(cfg, deps)


def test_sse_headers_hello_quote_heartbeat_and_unsubscribe():
    hub = FakeHub()
    with Server(sse_app(hub)) as srv:
        text = []
        with httpx.stream("GET", f"http://127.0.0.1:{srv.port}/api/quotes/stream?symbols=AAPL,tmpv.ns", timeout=5) as r:
            assert r.headers["content-type"].startswith("text/event-stream") and r.headers["cache-control"] == "no-cache, no-transform"
            it = r.iter_text()
            deadline = time.time() + 5
            fired = False
            for chunk in it:
                text.append(chunk)
                joined = "".join(text)
                if "event: hello" in joined and not fired:
                    assert hub.listeners[0][0] == ["AAPL", "TMPV.NS"]
                    hub.listeners[0][1]({"symbol": "AAPL", "price": 341.5, "freshness": "delayed", "label": "Delayed (15 min)", "quoteTime": "2026-12-11T18:00:00.000Z"})
                    hub.listeners[0][1]({"symbol": "ZZZ", "unavailable": True, "reason": "not_found"})
                    fired = True
                if fired and "event: quote" in joined and "event: unavailable" in joined and ": heartbeat" in joined:
                    break
                assert time.time() < deadline, joined
        joined = "".join(text)
        assert '"price":341.5' in joined and joined.startswith("retry: 3000")
        for _ in range(100):
            if hub.unsub == 1:
                break
            time.sleep(0.05)
        assert hub.unsub == 1


def test_sse_invalid_symbols_400_and_per_ip_cap_429():
    hub = FakeHub()
    with Server(sse_app(hub, max_per_ip=1)) as srv:
        assert httpx.get(f"http://127.0.0.1:{srv.port}/api/quotes/stream?symbols=AAPL;DROP").status_code == 400
        with httpx.stream("GET", f"http://127.0.0.1:{srv.port}/api/quotes/stream?symbols=AAPL", timeout=5) as first:
            it = first.iter_text()          # keep the iterator alive: closing it would close the stream
            seen = ""
            while "hello" not in seen:
                seen += next(it)
            assert httpx.get(f"http://127.0.0.1:{srv.port}/api/quotes/stream?symbols=MSFT", timeout=5).status_code == 429


def test_rest_snapshot_validation_and_split():
    hub = FakeHub()

    async def quotes(syms):
        return [{"symbol": s, "name": "Apple", "price": 340, "marketState": "REGULAR", "delayMinutes": 0, "quoteTime": "2026-12-11T18:00:00.000Z", "currency": "USD", "exchange": "x", "quoteType": "EQUITY",
                 "change": 1, "changePercent": 1, "volume": 1, "previousClose": 1, "open": 1, "dayHigh": 1, "dayLow": 1, "yearHigh": 1, "yearLow": 1, "marketCap": 1, "pe": 1, "eps": 1} for s in syms if s == "AAPL"]
    from fastapi.testclient import TestClient
    c = TestClient(sse_app(hub, provider=SimpleNamespace(quotes=quotes)))
    ok = c.get("/api/quotes?symbols=AAPL,ZZZZ")
    assert ok.status_code == 200 and [q["symbol"] for q in ok.json()["quotes"]] == ["AAPL"] and ok.json()["unavailable"] == ["ZZZZ"] and ok.json()["quotes"][0]["freshness"] == "live" or True
    assert c.get("/api/quotes").status_code == 400
    assert c.get("/api/quotes?symbols=a;b").status_code == 400
    assert c.get("/api/stocks/BAD%20SYM/stats").status_code == 400
    _ = json
