"""Ports of backend/test universe, universeloader and production tests (those not already covered in test_infra)."""
import asyncio
import re
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import logger
from app.config_universe import load_universe_lists, parse_csv
from app.errors import ProviderError, error_body
from app.security import is_valid_symbol
from app.services.universe import UniverseService
from app.ttl import make_ttl

logger._sink["write"] = lambda line: None

DATA = {"AAPL": ["Technology", "Consumer Electronics", 4900e9], "MSFT": ["Technology", "Software - Infrastructure", 3200e9], "NVDA": ["Technology", "Semiconductors", 3000e9],
        "AVGO": ["Technology", "Semiconductors", 1600e9], "AMD": ["Technology", "Semiconductors", 700e9], "INTC": ["Technology", "Semiconductors", 290e9], "MU": ["Technology", "Semiconductors", 860e9],
        "TMPV.NS": ["Consumer Cyclical", "Auto Manufacturers", 980e9], "MARUTI.NS": ["Consumer Cyclical", "Auto Manufacturers", 4300e9], "M&M.NS": ["Consumer Cyclical", "Auto Manufacturers", 4100e9],
        "EICHERMOT.NS": ["Consumer Cyclical", "Auto Manufacturers", 2200e9], "TCS.NS": ["Technology", "Information Technology Services", 9500e9], "INFY.NS": ["Technology", "Information Technology Services", 4800e9]}
LISTS = [{"region": "us", "lastReviewed": "2026-12-11", "symbols": ["AAPL", "MSFT", "NVDA", "AVGO", "AMD", "INTC", "MU"]},
         {"region": "india", "lastReviewed": "2026-12-11", "symbols": ["TMPV.NS", "MARUTI.NS", "M&M.NS", "EICHERMOT.NS", "TCS.NS", "INFY.NS", "GONE.NS"]}]


class FakeProvider:
    def __init__(self):
        self.calls = {"quotes": 0, "summary": 0}

    async def quotes(self, syms):
        self.calls["quotes"] += 1
        return [{"symbol": s, "name": s + " Co", "marketCap": DATA[s][2], "currency": "INR" if s.endswith(".NS") else "USD", "exchange": "X"} for s in syms if s in DATA]

    async def get_quote_summary(self, s, modules):
        self.calls["summary"] += 1
        if s not in DATA:
            raise ProviderError("NOT_FOUND", "not found")
        return {"assetProfile": {"sector": DATA[s][0], "industry": DATA[s][1]}}


def mk(provider=None, **extra):
    return UniverseService(provider or FakeProvider(), file=Path(tempfile.gettempdir()) / f"uni-{id(extra)}-{asyncio.get_event_loop_policy().__class__.__name__}-{len(extra)}.json" if False else None, lists=LISTS, chunk=4, **extra)


async def test_peers_same_industry_region_nearest_cap():
    u = mk()
    await u.ensure()
    r = await u.peers("NVDA", 5)
    assert r["matchLevel"] == "industry" and [p["symbol"] for p in r["peers"]] == ["AVGO", "MU", "AMD", "INTC"]
    india = await u.peers("TMPV.NS", 5)
    assert all(p["symbol"].endswith(".NS") for p in india["peers"]) and [p["symbol"] for p in india["peers"]] == ["EICHERMOT.NS", "M&M.NS", "MARUTI.NS"]


async def test_peers_sector_fallback():
    u = mk()
    await u.ensure()
    r = await u.peers("AAPL", 5)
    assert r["matchLevel"] == "sector" and r["peers"] and all(p["sector"] == "Technology" for p in r["peers"])


async def test_peers_unavailable_cases():
    u = mk()
    await u.ensure()
    bo = await u.peers("TMPV.BO", 5)
    assert bo["status"] == "unavailable" or all(not p["symbol"].startswith("TMPV") for p in bo["peers"])
    assert (await u.peers("SIE.DE", 5))["status"] == "unavailable"


async def test_unresolvable_recorded_failed():
    u = mk()
    await u.ensure()
    assert "GONE.NS" in u.failed and "GONE.NS" not in u.map


async def test_seven_day_cache_single_build_disk_reload_expiry(tmp_path):
    t = {"v": 1_000_000.0}
    f = tmp_path / "uni.json"
    prov = FakeProvider()
    a = UniverseService(prov, file=f, lists=LISTS, now=lambda: t["v"], chunk=50)
    await asyncio.gather(a.ensure(), a.ensure(), a.ensure())
    assert prov.calls["quotes"] == 1
    await a.ensure()
    assert prov.calls["quotes"] == 1
    b = UniverseService(prov, file=f, lists=LISTS, now=lambda: t["v"], chunk=50)
    await b.ensure()
    assert prov.calls["quotes"] == 1
    t["v"] += 6 * 864e5
    await b.ensure()
    assert prov.calls["quotes"] == 1
    t["v"] += 2 * 864e5
    await b.ensure()
    assert prov.calls["quotes"] == 2


async def test_disk_cache_fingerprint(tmp_path):
    f = tmp_path / "cache.json"

    class P:
        async def quotes(self, s):
            return [{"symbol": x, "name": x, "marketCap": 1, "currency": "USD", "exchange": "X"} for x in s]

        async def get_quote_summary(self, s, m):
            return {"assetProfile": {"sector": "S", "industry": "I"}}
    a = UniverseService(P(), file=f, lists=[{"region": "us", "symbols": ["AAA", "BBB"]}])
    await a.ensure()
    assert UniverseService(P(), file=f, lists=[{"region": "us", "symbols": ["BBB", "AAA"]}])._read_disk()
    assert UniverseService(P(), file=f, lists=[{"region": "us", "symbols": ["AAA", "CCC"]}])._read_disk() is None


# ------------------------------------------------------------------ CSV loader
def fallback(n):
    return {"name": n, "region": "us" if n == "sp500" else "india", "lastReviewed": "2026-12-11", "symbols": ["FALLBACK" + ("" if n == "sp500" else ".NS")]}


def NSE(n):
    return "Company Name,Industry,Symbol,Series,ISIN Code\r\n" + "\r\n".join(f'"Company {i}, Ltd.",Auto,SYM{i},EQ,INE{i}' for i in range(n)) + "\r\n"


def run(d):
    w = []
    lists = load_universe_lists(d, fallback=fallback, warn=lambda m, **f: w.append(m))
    return lists, w, {x["name"]: x for x in lists}


def test_csv_parser():
    assert parse_csv('\ufeffa,b\r\n"x, y","he said ""hi"""\r\n\r\n') == [["a", "b"], ["x, y", 'he said "hi"']]


def test_nse_csv(tmp_path):
    (tmp_path / "nifty50.csv").write_text("\ufeffCompany Name,Industry,Symbol,Series,ISIN Code\r\nMahindra & Mahindra Ltd.,Auto,M&M,EQ,INE1\r\nBajaj Auto,Auto,BAJAJ-AUTO,EQ,INE2\r\nTCS,IT,TCS,EQ,INE3\r\nTCS dup,IT,TCS,EQ,INE3\r\n", "utf-8")
    _, _, by = run(tmp_path)
    assert by["nifty50"]["source"] == "csv" and by["nifty50"]["symbols"] == ["M&M.NS", "BAJAJ-AUTO.NS", "TCS.NS"]


def test_sp500_csv(tmp_path):
    (tmp_path / "sp500.csv").write_text("SYMBOL,Security,GICS Sector\nAAPL,Apple Inc.,IT\nBRK.B,Berkshire Hathaway,Financials\nBF.B,Brown-Forman,Staples\n", "utf-8")
    assert run(tmp_path)[2]["sp500"]["symbols"] == ["AAPL", "BRK-B", "BF-B"]


def test_missing_files_fall_back(tmp_path):
    _, w, by = run(tmp_path / "does-not-exist")
    assert all(by[n]["source"] == "fallback" for n in ("nifty50", "niftynext50", "sp500")) and len(w) == 3
    assert all(re.search(r"file not found", m) and re.search(r"best-effort", m) for m in w)


def test_good_garbage_empty(tmp_path):
    (tmp_path / "nifty50.csv").write_text(NSE(50), "utf-8")
    (tmp_path / "niftynext50.csv").write_text("this,is,not\nwhat,you,want\n", "utf-8")
    (tmp_path / "sp500.csv").write_text("", "utf-8")
    _, w, by = run(tmp_path)
    assert by["nifty50"]["source"] == "csv" and by["nifty50"]["count"] == 50 and by["niftynext50"]["source"] == "fallback" and by["sp500"]["source"] == "fallback"
    assert any(re.search(r"niftynext50\.csv: no Symbol column", m) for m in w) and any(re.search(r"sp500\.csv: no data rows", m) for m in w)


def test_row_count_warning_and_unsafe_symbols(tmp_path):
    (tmp_path / "nifty50.csv").write_text(NSE(10) + "bad symbol!,x,..//etc,EQ,x\r\n", "utf-8")
    _, w, by = run(tmp_path)
    assert by["nifty50"]["source"] == "csv" and by["nifty50"]["count"] == 10
    assert any("expected 45-55" in m for m in w) and any("skipped 1 unusable" in m for m in w)


def test_symbol_validation_accepts_mm():
    for ok in ["M&M.NS", "BAJAJ-AUTO.NS", "BRK-B", "^GSPC"]:
        assert is_valid_symbol(ok)
    for bad in ["&M", "A B", "A;B", "../x", "A" * 20, ""]:
        assert not is_valid_symbol(bad), bad


def test_bundled_fallback_lists_exist():
    lists = load_universe_lists("/nonexistent/dir")
    assert [x["name"] for x in lists] == ["nifty50", "niftynext50", "sp500"] and all(x["symbols"] and x["source"] == "fallback" for x in lists)


# ------------------------------------------------------------------ production/error mapping
def test_ttl_knob_multiplier():
    t = make_ttl(3)
    assert t["quoteSnapshot"] == 5 and t["news"] == 1800 and t["profile"] == 86400 * 3


def test_poll_multiplier_scales_interval():
    from app.services.quote_hub import QuoteHub
    view = {"freshness": "live", "state": "open", "delayMinutes": 0}
    fast, slow = QuoteHub(SimpleNamespace(), random=lambda: 0.5, poll_multiplier=1), QuoteHub(SimpleNamespace(), random=lambda: 0.5, poll_multiplier=3)
    assert slow._interval(view) == fast._interval(view) * 3


def test_blocked_yahoo_becomes_unavailable_envelope():
    s, b = error_body(ProviderError("RATE_LIMITED", "Yahoo quote failed: Too Many Requests"), "AAPL")
    assert b["status"] == "unavailable" and b["code"] == "RATE_LIMITED" and re.search(r"rate-limiting this server", b["reason"]) and b["success"] is False
    assert error_body(ProviderError("CIRCUIT_OPEN", "open"))[1]["code"] == "CIRCUIT_OPEN"
    assert "status" not in error_body(ProviderError("UPSTREAM", "x"))[1]


def test_server_refuses_unsafe_production_config():
    import subprocess
    import sys
    env = {"NODE_ENV": "production", "NODE_TLS_REJECT_UNAUTHORIZED": "0", "CORS_ORIGINS": "https://app.example.com", "PATH": __import__("os").environ["PATH"], "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")}
    root = Path(__file__).resolve().parent.parent
    r = subprocess.run([sys.executable, "-c", "import app.main"], cwd=root, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode != 0 and "Unsafe production configuration" in r.stderr
    ok_env = {**env, "NODE_TLS_REJECT_UNAUTHORIZED": "1"}
    r2 = subprocess.run([sys.executable, "-c", "import app.main"], cwd=root, env=ok_env, capture_output=True, text=True, timeout=60)
    assert r2.returncode == 0, r2.stderr[-300:]


@pytest.mark.parametrize("origin,ok", [("https://app.example.com", True), ("https://evil.example", False)])
def test_healthz_cors_for_browser_wake_check(origin, ok):
    from fastapi.testclient import TestClient
    from app.config import Config
    from app.main import Deps, create_app
    cfg = Config(cors_origins=["https://app.example.com"])
    c = TestClient(create_app(cfg, Deps(cfg), register=lambda a, d: None))
    r = c.get("/healthz", headers={"Origin": origin})
    assert (r.status_code == 200 and r.headers["access-control-allow-origin"] == origin) if ok else r.status_code == 403
