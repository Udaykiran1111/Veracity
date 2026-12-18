import asyncio

import pytest
from fastapi.testclient import TestClient

from app.cache import CacheService, is_cacheable
from app.config import Config, load_config, production_problems, validate, UnsafeConfig
from app.errors import ProviderError, classify, error_body
from app.limiter import Limiter
from app.logger import _sink, info
from app.main import Deps, create_app
from app.security import RateLimiter, is_valid_symbol, parse_symbols
from app.ttl import make_ttl


def test_symbol_validation():
    for ok in ["AAPL", "TMPV.NS", "^GSPC", "BRK-B", "GC=F", "tcs.bo", "M&M.NS"]:
        assert is_valid_symbol(ok), ok
    for bad in ["", "AAPL;DROP", "../etc", "A B", "x" * 20, "<script>", "AAPL\nX"]:
        assert not is_valid_symbol(bad), bad


def test_parse_symbols():
    assert parse_symbols("aapl,AAPL,msft")["symbols"] == ["AAPL", "MSFT"]
    assert parse_symbols("")["error"]
    assert parse_symbols(",".join(f"S{i}" for i in range(30)))["error"]
    assert parse_symbols("AAPL,bad!sym")["error"]


def test_rate_limiter_window():
    t = [0]
    rl = RateLimiter(1000, 3, now=lambda: t[0])
    assert all(rl.check("a")[0] for _ in range(3))
    ok, _, retry = rl.check("a")
    assert not ok and retry >= 1
    assert rl.check("b")[0]
    t[0] = 1500
    assert rl.check("a")[0]


def test_error_classification_and_envelope():
    assert classify(Exception("Quote not found for symbol: ZZZ")) == "NOT_FOUND"
    assert classify(Exception("Too Many Requests")) == "RATE_LIMITED"
    assert classify(Exception("something odd")) == "INTERNAL"
    s, b = error_body(ProviderError("NOT_FOUND", "x"), "ZZZ")
    assert s == 404 and b == {"success": False, "code": "SYMBOL_NOT_FOUND", "message": "No data found for ZZZ", "symbol": "ZZZ"}
    s, b = error_body(ProviderError("UPSTREAM", "boom with secret detail"))
    assert s == 502 and "secret" not in str(b)
    s, b = error_body(ProviderError("RATE_LIMITED", "429"))
    assert s == 429 and b["status"] == "unavailable" and b["code"] == "RATE_LIMITED" and b["reason"]
    s, b = error_body(ProviderError("CIRCUIT_OPEN", "open"))
    assert s == 503 and b["code"] == "CIRCUIT_OPEN"


def test_ttl_multiplier_skips_quote_snapshot():
    t = make_ttl(3)
    assert t["quoteSnapshot"] == 5 and t["statements"] == 86400 * 3 and t["intraday"] == 180


async def test_cache_ttl_lru_and_single_flight():
    clock = [1_000_000]
    c = CacheService(max_entries=3, now=lambda: clock[0])
    c.set("k", {"a": 1}, 10)
    assert c.get("k") == {"a": 1}
    clock[0] += 11_000
    assert c.get("k") is None
    for k in "abc":
        c.set(k, 1)
    c.get("a"); c.set("d", 4)
    assert c.get("b") is None and c.get("a") == 1

    calls = 0

    async def slow():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.02)
        return {"v": 1}
    r = await asyncio.gather(*[CacheService().wrap("x", 5, slow) for _ in range(1)])
    cc = CacheService()
    calls = 0
    r = await asyncio.gather(*[cc.wrap("x", 5, slow) for _ in range(5)])
    assert calls == 1 and all(x == {"v": 1} for x in r) and cc.stats["coalesced"] == 4


async def test_cache_never_stores_failures_or_unavailable():
    c = CacheService()

    async def boom():
        raise RuntimeError("x")
    with pytest.raises(RuntimeError):
        await c.wrap("e", 5, boom)
    assert c.get("e") is None and not c.inflight
    for bad in ({"status": "unavailable"}, {"unavailable": True}, [], None):
        assert not is_cacheable(bad)

    async def un():
        return {"status": "unavailable"}
    await c.wrap("u", 5, un)
    assert c.get("u") is None


async def test_limiter_budget_and_concurrency():
    t = [0.0]
    slept = []

    async def fake_sleep(ms):
        slept.append(ms)
        t[0] += ms
    lim = Limiter(rate_per_sec=2, burst=2, max_concurrent=1, now=lambda: t[0], sleep=fake_sleep)
    order = []

    async def job(i):
        order.append(("start", i))
        await asyncio.sleep(0)
        order.append(("end", i))
        return i
    res = await asyncio.gather(*[lim.schedule(lambda i=i: job(i)) for i in range(4)])
    assert res == [0, 1, 2, 3]
    assert slept, "burst of 2 then waiting for tokens"
    # concurrency 1: never two jobs in flight
    depth = 0
    for kind, _ in order:
        depth += 1 if kind == "start" else -1
        assert depth <= 1


def test_logger_redacts_secrets():
    out = []
    old = _sink["write"]
    _sink["write"] = out.append
    try:
        info("x", api_key="SHOULD-NOT-APPEAR", token="t", ok=1)
    finally:
        _sink["write"] = old
    assert "SHOULD-NOT-APPEAR" not in out[0] and "[REDACTED]" in out[0] and '"ok": 1' in out[0]


def prod(**kw):
    c = Config(env="production", cors_origins=["https://app.example.com"], cache_ttl_multiplier=3)
    for k, v in kw.items():
        setattr(c, k, v)
    return c


def test_production_checks():
    assert production_problems(prod())["fatal"] == []
    assert production_problems(prod(tls_override=True))["fatal"]
    assert production_problems(prod(cors_origins=["*"]))["fatal"]
    assert production_problems(prod(cors_origins=["https://a.com/"]))["fatal"]
    assert production_problems(prod(cors_origins=["http://x.com"]))["fatal"]
    assert production_problems(prod(cors_origins=[]))["fatal"]
    assert any("localhost" in w for w in production_problems(prod(cors_origins=["http://localhost:5173"]))["warn"])
    assert any("sslmode" in w for w in production_problems(prod(database_url="postgres://u:p@db.example.com/x"))["warn"])
    assert production_problems(Config(env="development", cors_origins=["*"]))["fatal"] == []
    with pytest.raises(UnsafeConfig):
        validate(prod(tls_override=True), warn=lambda m: None)


def test_config_reads_same_env_names_and_ignores_debug_in_production():
    c = load_config({"PORT": "5001", "CORS_ORIGINS": "https://a.com, https://b.com", "LLM_DEBUG_FAIL": "all", "NEWS_GOOGLE_RSS": "false",
                     "DATABASE_URL": "\"postgres://x\"", "YAHOO_RPS": "3", "CACHE_TTL_MULTIPLIER": "3"}, read_dotenv=False)
    assert c.port == 5001 and c.cors_origins == ["https://a.com", "https://b.com"] and c.llm["debug_fail"] == "all"
    assert c.features["google_news_rss"] is False and c.features["scorecard_draft_api"] is True
    assert c.database_url == "postgres://x" and c.yahoo_rps == 3 and c.cache_ttl_multiplier == 3
    assert c.llm["primary_model"] == "gemini-2.5-flash" and c.llm["fallback_model"] == "gemini-3.5-flash-lite" and c.llm["groq_model"] == "openai/gpt-oss-120b"
    p = load_config({"NODE_ENV": "production", "LLM_DEBUG_FAIL": "all"}, read_dotenv=False)
    assert p.llm["debug_fail"] is None and p.is_production


def make_client(**kw):
    cfg = Config(cors_origins=["http://localhost:5173"])
    app = create_app(cfg, Deps(cfg), register=lambda a, d: None, **kw)
    return TestClient(app)


def test_healthz_has_cors_and_security_headers_and_skips_rate_limit():
    c = make_client(rate_limits={"global": 2})
    for _ in range(5):
        r = c.get("/healthz", headers={"Origin": "http://localhost:5173"})
        assert r.status_code == 200 and r.json()["status"] == "ok"
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer" and r.headers["cross-origin-resource-policy"] == "same-site"
    assert [c.get("/").status_code for _ in range(3)] == [200, 200, 429]


def test_cors_rejects_unknown_origin_and_answers_preflight():
    c = make_client()
    r = c.get("/healthz", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["code"] == "CORS_FORBIDDEN" and "access-control-allow-origin" not in r.headers
    r = c.options("/api/x", headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 204 and "GET,POST" in r.headers["access-control-allow-methods"]


def test_unknown_route_and_error_envelope():
    c = make_client()
    r = c.get("/api/nope")
    assert r.status_code == 404 and r.json() == {"success": False, "code": "NOT_FOUND", "message": "Route not found"}


def test_rate_limit_envelope_has_retry_after():
    c = make_client(rate_limits={"global": 1})
    c.get("/")
    r = c.get("/")
    assert r.status_code == 429 and r.json()["code"] == "RATE_LIMITED" and int(r.headers["retry-after"]) >= 1 and r.json()["retryAfter"] >= 1


def test_body_too_large():
    c = make_client()
    r = c.post("/api/x", content=b"x" * 30000, headers={"content-type": "application/json"})
    assert r.status_code == 413
