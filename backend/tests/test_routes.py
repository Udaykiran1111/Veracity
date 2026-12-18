"""Ports of backend/test stocksroutes, analysisroutes, research (service + SSE route) and report tests, through the real FastAPI app with fakes injected."""
import asyncio
import json
import re
import time
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app import logger
from app.cache import CacheService
from app.config import load_config
from app.errors import ProviderError
from app.evidence.build import build_evidence
from app.main import create_app
from app.providers.envelope import ok, unavailable
from app.report.check import unsupported
from app.report.format import fmt_evidence
from app.report.render import DISCLAIMER, render_html, render_markdown
from app.scorecard.scorecard import evaluate
from app.services.evidence_service import EvidenceService
from app.services.research import ResearchService
from app.services.wiring import Services
from app.ttl import make_ttl
from app.util import Signal
from tests import fixtures as F
from tests.test_client_hub_sse import Server

logger._sink["write"] = lambda line: None
inp = F.mk_input()


def cfg(**features):
    c = load_config({}, read_dotenv=False)
    c.features = {"auth": False, "watchlist_api": False, "google_news_rss": True, "scorecard_draft_api": True, **features}
    return c


def services(provider=None, chain=None, **kw):
    c = kw.pop("cfg", None) or cfg()
    S = Services(c, provider=provider or SimpleNamespace(), chain=chain or SimpleNamespace(), universe=SimpleNamespace(status=lambda: {}), **kw)
    return S


def client(S):
    return TestClient(create_app(S.cfg, S))


# ------------------------------------------------------------------ stocks routes
def test_stats_envelope_cache_validation_404():
    calls = {"n": 0}

    async def get_stats(s):
        calls["n"] += 1
        if s == "ZZZZ":
            raise ProviderError("NOT_FOUND", "Quote not found")
        return ok({"symbol": s, "metrics": {}}, asOf="2026-12-11T10:00:00Z")

    async def get_about(s):
        return unavailable("nothing")
    c = client(services(SimpleNamespace(get_stats=get_stats, get_about=get_about, get_statements=None)))
    a = c.get("/api/stocks/aapl/stats")
    assert a.status_code == 200 and (a.json()["success"], a.json()["status"], a.json()["provider"]) == (True, "ok", "yahoo") and a.json()["data"]["symbol"] == "AAPL"
    c.get("/api/stocks/AAPL/stats")
    assert calls["n"] == 1
    nf = c.get("/api/stocks/ZZZZ/stats")
    assert nf.status_code == 404 and nf.json()["code"] == "SYMBOL_NOT_FOUND"
    assert c.get("/api/stocks/BAD%20SYM/stats").status_code == 400
    assert c.get("/api/stocks/AAPL/statements?type=weird").status_code == 400
    u = c.get("/api/stocks/AAPL/about")
    assert u.json()["status"] == "unavailable" and u.json()["data"] is None


def test_unavailable_not_cached():
    n = {"v": 0}

    async def get_about(s):
        n["v"] += 1
        return unavailable("x")
    c = client(services(SimpleNamespace(get_about=get_about)))
    c.get("/api/stocks/AAPL/about")
    c.get("/api/stocks/AAPL/about")
    assert n["v"] == 2


async def test_india_movers_one_batch_ranked():
    batches = {"n": 0}

    def row(symbol, price, pct, vol):
        return {"symbol": symbol, "name": symbol, "price": price, "changePercent": pct, "volume": vol, "marketState": "POSTPOST", "delayMinutes": 15, "quoteTime": "2026-12-11T10:00:00.000Z", "currency": "INR",
                "exchange": "NSE", "quoteType": "EQUITY", "change": 0, "previousClose": 1, "open": 1, "dayHigh": 1, "dayLow": 1, "yearHigh": 1, "yearLow": 1, "marketCap": 1, "pe": 1, "eps": 1}

    async def quotes(syms):
        batches["n"] += 1
        assert len(syms) >= 90
        return [row("TCS.NS", 100, 3, 10), row("INFY.NS", 200, 1, 10), row("RELIANCE.NS", 50, -2, 100), row("HDFCBANK.NS", 10, -4, 5)]
    S = services(SimpleNamespace(quotes=quotes))
    g = await S.market.get_movers_by_kind("gainers", "india")
    assert [q["symbol"] for q in g["quotes"]] == ["TCS.NS", "INFY.NS"]
    assert [q["symbol"] for q in (await S.market.get_movers_by_kind("losers", "india"))["quotes"]] == ["HDFCBANK.NS", "RELIANCE.NS"]
    assert (await S.market.get_movers_by_kind("active", "india"))["quotes"][0]["symbol"] == "RELIANCE.NS"
    assert batches["n"] == 1 and "not an official NSE list" in g["basis"] and g["sessionClosed"] is True


def test_movers_validation_and_regions():
    c = client(services(SimpleNamespace()))
    assert c.get("/api/market/movers/list?kind=weird").status_code == 400
    r = c.get("/api/market/movers/list?region=uk&kind=gainers")
    assert r.json()["unavailable"] is True and r.json()["quotes"] == []
    assert c.get("/api/market/indices?region=mars").status_code == 400


# ------------------------------------------------------------------ analysis / evidence routes
GOOD = json.dumps({"claims": [{"text": "The net profit margin over the trailing twelve months is 26%.", "evidenceIds": ["profitability.net_margin"]},
                              {"text": "Return on equity is 150% (trailing twelve months).", "evidenceIds": ["profitability.roe"]},
                              {"text": "Trailing P/E is 23 against a peer median of 21.", "evidenceIds": ["valuation.pe_ttm", "peers.median_pe"]}]})


def fake_chain(mode="ok"):
    class C:
        calls = 0

        async def generate_json(self, req):
            self.calls += 1
            if req.get("signal") is not None and req["signal"].aborted:
                return {"status": "unavailable", "reason": "cancelled", "attempts": []}
            return {"status": "unavailable", "reason": "all tiers failed", "attempts": []} if mode == "down" else {"status": "ok", "text": GOOD, "tier": "gemini", "model": "m", "attempts": []}
    return C()


def fake_provider(delay=0.0):
    async def d(v, ms=0):
        await asyncio.sleep(ms / 1000)
        return v

    async def get_stats(s):
        if s == "ZZZZ":
            raise ProviderError("NOT_FOUND", "nf")
        return inp["stats"]

    async def get_statements(s, kind="income", period="annual"):
        return await d(inp["statements"][kind], delay * 60)
    return SimpleNamespace(get_stats=get_stats, get_about=lambda s: d(inp["about"], delay * 30), get_fundamentals=lambda s: d(inp["fundamentals"], delay * 10),
                           get_statements=get_statements, get_chart_ohlcv=lambda s, r: d(inp["chart"], delay * 5))


def wire(S, peers=None, news=None, peers_delay=0, news_delay=0):
    async def peers_for(s):
        await asyncio.sleep(peers_delay / 1000)
        return peers or inp["peers"]

    async def news_for(s):
        await asyncio.sleep(news_delay / 1000)
        return news or inp["news"]
    S.stock_data.peers_for, S.stock_data.news_for = peers_for, news_for
    return S


def test_evidence_only_route_and_404():
    c = client(wire(services(fake_provider())))
    r = c.get("/api/stocks/test/evidence")
    assert r.status_code == 200 and len(r.json()["evidence"]["items"]) >= 30 and "scorecard" not in r.json() and "verdict" not in r.json()
    assert c.get("/api/stocks/ZZZZ/evidence").status_code == 404


def test_draft_scorecard_hidden_unless_flag_on():
    off = client(wire(services(fake_provider(), fake_chain(), cfg=cfg(scorecard_draft_api=False))))
    r = off.get("/api/stocks/TEST/analysis?narrative=1")
    assert r.json()["scorecardAvailable"] is False and "scorecard" not in r.json() and '"verdict"' not in r.text and r.json()["narrative"]["status"] == "ok"
    on = client(wire(services(fake_provider(), fake_chain())))
    r = on.get("/api/stocks/TEST/analysis")
    assert r.json()["scorecard"]["draft"] is False and r.json()["scorecard"]["verdict"] in ("BUY", "HOLD", "AVOID", "INSUFFICIENT DATA") and "narrative" not in r.json()


def test_llm_outage_still_returns_verdict():
    r = client(wire(services(fake_provider(), fake_chain("down")))).get("/api/stocks/TEST/analysis?narrative=1")
    assert r.status_code == 200 and r.json()["narrative"]["status"] == "unavailable" and r.json()["narrative"]["claims"] == []
    assert r.json()["scorecard"]["verdict"] == evaluate(build_evidence(F.mk_input()))["verdict"]


async def test_failing_optional_source_does_not_break_analysis():
    S = wire(services(fake_provider(), fake_chain()))

    async def boom(s):
        raise RuntimeError("universe down")
    S.stock_data.peers_for = boom
    r = await S.analyze("TEST")
    assert r["evidence"]["inputs"]["peers"] == "unavailable" and next(i for i in r["evidence"]["items"] if i["id"] == "peers.count")["status"] == "unavailable" and r["scorecard"]["verdict"]


async def test_hanging_peer_lookup_is_cut_off():
    S = services(fake_provider())

    async def hang(s):
        await asyncio.sleep(60)
    S.stock_data.peers_for = hang

    async def news(s):
        return inp["news"]
    S.stock_data.news_for = news
    S.evidence_service.peers_timeout_ms = 50
    r = await S.evidence_service.collect("TEST")
    assert r["inputs"]["peers"] == "unavailable"


def test_analysis_rate_limit_and_ask_validation():
    c = client(wire(services(fake_provider(), fake_chain())))
    for _ in range(10):
        assert c.get("/api/stocks/TEST/analysis").status_code == 200
    r = c.get("/api/stocks/TEST/analysis")
    assert r.status_code == 429 and r.json()["code"] == "RATE_LIMITED"


def test_ask_route_validation():
    S = services(fake_provider(), fake_chain())

    async def ask(symbol, question, signal=None):
        return {"status": "invalid", "message": "short"} if len(question) < 3 else {"status": "ok", "answer": {"claims": []}, "symbol": symbol}
    S.ask = ask
    c = client(S)
    assert c.post("/api/stocks/AAPL/ask", json={"question": "What is the margin?"}).json()["symbol"] == "AAPL"
    assert c.post("/api/stocks/AAPL/ask", json={"question": "x"}).status_code == 400
    assert c.post("/api/stocks/AAPL/ask", json={}).status_code == 400
    assert c.post("/api/stocks/BAD%20SYM/ask", json={"question": "hello there"}).status_code == 400
    assert c.post("/api/stocks/AAPL/ask", content=b"{not json", headers={"content-type": "application/json"}).status_code == 400


# ------------------------------------------------------------------ research service
def mk_research(chain, provider=None, peers_delay=90, news_delay=20, S_hook=None):
    S = wire(services(provider or fake_provider(delay=1.0), chain), peers_delay=peers_delay, news_delay=news_delay)
    S.cache.clear()
    return S


async def test_stage_events_follow_real_completion_order():
    S = mk_research(fake_chain())
    events = []
    t0 = time.time()
    res = await S.research.run("TEST", emit=lambda e, d: events.append({**d, "at": time.time() - t0}))
    names = [x["stage"] for x in events]
    assert names[0] == "validated" and names[-4:] == ["evidence", "scorecard", "narrative", "done"]
    par = names[1:6]
    assert sorted(par) == ["financials", "news", "peers", "prices", "profile"] and par.index("news") < par.index("peers")
    assert next(x for x in events if x["stage"] == "news")["at"] < next(x for x in events if x["stage"] == "peers")["at"]
    assert all(x["status"] in ("ok", "partial", "unavailable") and isinstance(x["durationMs"], (int, float)) and x["summary"] for x in events)
    assert res["scorecard"]["draft"] is False and res["narrative"]["status"] == "ok"


async def test_failing_optional_source_partial_stage():
    p = fake_provider(delay=1.0)

    async def boom(s):
        raise RuntimeError("boom")
    p.get_fundamentals = boom
    S = mk_research(fake_chain(), p)
    events = []
    res = await S.research.run("TEST", emit=lambda e, d: events.append(d))
    assert next(x for x in events if x["stage"] == "profile")["status"] == "partial" and res["scorecard"]["verdict"]


async def test_unknown_symbol_rejects_before_other_stages():
    S = mk_research(fake_chain())
    events = []
    with pytest.raises(ProviderError) as e:
        await S.research.run("ZZZZ", emit=lambda ev, d: events.append(d["stage"]))
    assert e.value.code == "NOT_FOUND" and events == []


async def test_narrative_cache_by_evidence_hash():
    chain = fake_chain()
    S = mk_research(chain)
    a = await S.research.run("TEST")
    b = await S.research.run("TEST")
    assert chain.calls == 1 and b["narrative"]["cached"] is True and a["meta"]["evidenceHash"] == b["meta"]["evidenceHash"]
    inp["stats"]["data"]["metrics"]["price"] = {"value": 151}
    try:
        c = await S.research.run("TEST")
        assert chain.calls == 2 and c["meta"]["evidenceHash"] != a["meta"]["evidenceHash"]
    finally:
        inp["stats"]["data"]["metrics"]["price"] = {"value": 150}


async def test_llm_down_nothing_cached():
    chain = fake_chain("down")
    S = mk_research(chain)
    res = await S.research.run("TEST")
    assert res["narrative"]["status"] == "unavailable" and res["narrative"]["claims"] == [] and res["scorecard"]["verdict"]
    assert not S.cache.get(f"narr:{res['meta']['evidenceHash']}") and not S.cache.get("research:TEST")
    await S.research.run("TEST")
    assert chain.calls == 2


async def test_abort_cancels_the_work():
    chain = fake_chain()
    S = mk_research(chain)
    sig = Signal()
    with pytest.raises(Exception) as e:
        await S.research.run("TEST", signal=sig, emit=lambda ev, d: sig.abort() if d["stage"] == "news" else None)
    assert getattr(e.value, "code", None) == "ABORTED" and chain.calls == 0


# ------------------------------------------------------------------ research SSE route over a real socket
def parse_sse(raw):
    events = []
    for blk in raw.split("\n\n"):
        m = re.search(r"^event: (.*)$", blk, re.M)
        d = re.search(r"^data: (.*)$", blk, re.M)
        if m and d:
            events.append((m.group(1), json.loads(d.group(1))))
    return events


def boot(S, **limits):
    S.research_limits = {"heartbeat_ms": 40, **limits}
    return Server(create_app(S.cfg, S))


def test_sse_route_hello_stages_heartbeat_result():
    S = mk_research(fake_chain())
    with boot(S) as srv:
        r = httpx.get(f"http://127.0.0.1:{srv.port}/api/research/stream/TEST", timeout=30)
        assert r.status_code == 200
        ev = parse_sse(r.text)
        kinds = [k for k, _ in ev]
        assert kinds[0] == "hello" and kinds[-1] == "result" and len([k for k in kinds if k == "stage"]) >= 9
        assert ": heartbeat" in r.text
        res = ev[-1][1]
        assert res["symbol"] == "TEST" and res["scorecard"]["verdict"] and len(res["evidence"]["items"]) >= 30


def test_sse_route_unknown_symbol_error_event():
    S = mk_research(fake_chain())
    with boot(S) as srv:
        ev = parse_sse(httpx.get(f"http://127.0.0.1:{srv.port}/api/research/stream/ZZZZ", timeout=30).text)
        assert ev[-1][0] == "error" and ev[-1][1]["code"] == "SYMBOL_NOT_FOUND"


def test_sse_route_disconnect_aborts_the_run():
    state = {"aborted": False, "started": False}

    class Slow:
        async def run(self, sym, emit=None, signal=None, narrative=True):
            state["started"] = True
            try:
                while not signal.aborted:
                    await asyncio.sleep(0.01)
            finally:
                state["aborted"] = True

    S = mk_research(fake_chain())
    S.research = Slow()
    with boot(S) as srv:
        with httpx.stream("GET", f"http://127.0.0.1:{srv.port}/api/research/stream/TEST", timeout=5) as r:
            it = r.iter_text()
            while not state["started"]:
                next(it)
        for _ in range(100):
            if state["aborted"]:
                break
            time.sleep(0.05)
        assert state["aborted"] is True


def test_sse_route_concurrency_cap_429():
    class Hang:
        async def run(self, *a, **k):
            await asyncio.sleep(60)
    S = mk_research(fake_chain())
    S.research = Hang()
    with boot(S, max_per_ip=1) as srv:
        with httpx.stream("GET", f"http://127.0.0.1:{srv.port}/api/research/stream/AAA", timeout=5) as first:
            it = first.iter_text()
            next(it)
            time.sleep(0.1)
            r = httpx.get(f"http://127.0.0.1:{srv.port}/api/research/stream/BBB", timeout=5)
            assert r.status_code == 429 and r.json()["code"] == "RESEARCH_BUSY"
            _ = it


# ------------------------------------------------------------------ report
def mk_result(i=None, narrative=None):
    evidence = build_evidence(i or F.mk_input())
    return {"symbol": "TEST", "generatedAt": "2026-12-11T20:00:00.000Z", "evidence": evidence, "scorecard": evaluate(evidence),
            "narrative": narrative or {"status": "ok", "claims": [{"text": "The net profit margin over the trailing twelve months is 26%.", "evidenceIds": ["profitability.net_margin"]}], "rejected": []}, "meta": {}}


def test_markdown_sections_disclaimer_links():
    md = render_markdown(mk_result())
    for h in ["## 1. Summary", "## 2. Verdict and rules", "## 3. Key metrics", "## 4. News", "## 5. Risks and caveats", "## 6. Peers", "## 7. Evidence appendix"]:
        assert h in md, h
    assert DISCLAIMER in md and "Generated at: 2026-12-11T20:00:00.000Z" in md
    assert re.search(r"\[Company beats estimates and raises dividend\]\(https://n\.example/0\)", md) and "| profitability.net_margin |" in md
    assert re.search(r"\*\*(BUY|HOLD|AVOID|INSUFFICIENT DATA)\*\*", md) and "AI-written, grounded in evidence" in md


def test_html_print_css_fonts_escaping():
    i = F.mk_input()
    i["news"]["data"]["items"][0]["title"] = 'Evil <script>alert(1)</script> "headline" & more'
    html = render_html(mk_result(i))
    assert re.search(r"@page \{ size: A4", html) and 'font-family:"IBM Plex Mono"' in html and "data:font/woff2;base64," in html
    assert not re.search(r"<script", html, re.I) and "&lt;script&gt;alert(1)&lt;/script&gt;" in html and DISCLAIMER.replace('"', "&quot;") in html


def test_report_unavailable_narrative_and_number_check():
    md = render_markdown(mk_result(narrative={"status": "unavailable", "reason": "all tiers failed", "claims": [], "rejected": []}))
    assert re.search(r"Narrative unavailable\. all tiers failed", md) and "## 2. Verdict" in md
    r = mk_result()
    md = render_markdown(r)
    assert unsupported(md, r) == [] and len(unsupported(md + "\nRevenue was $987.65B last year.", r)) >= 1


def test_all_missing_report_never_zero():
    evidence = build_evidence(F.all_missing())
    md = render_markdown({"symbol": "NONE", "generatedAt": "2026-12-11T20:00:00.000Z", "evidence": evidence, "scorecard": evaluate(evidence), "narrative": {"status": "unavailable", "claims": [], "rejected": []}, "meta": {}})
    assert "INSUFFICIENT DATA" in md and "Data unavailable" in md and "$0.00" not in md


def test_report_formatting():
    assert fmt_evidence({"status": "ok", "unit": "currency", "currency": "INR", "value": 98208e7}) == "₹98,208 Cr"
    assert fmt_evidence({"status": "ok", "unit": "currency", "currency": "INR", "value": 3.72e12}) == "₹3.72 L Cr"
    assert fmt_evidence({"status": "ok", "unit": "currency", "currency": "USD", "value": -1.2}) == "-$1.20"
    assert fmt_evidence({"status": "not_meaningful", "value": None}) == "Not meaningful"


def test_report_route():
    S = services(SimpleNamespace(), SimpleNamespace())

    async def latest(s, **kw):
        if s == "ZZZZ":
            raise ProviderError("NOT_FOUND", "nf")
        return mk_result()
    S.research = SimpleNamespace(latest=latest)
    c = client(S)
    a = c.get("/api/report/TEST?format=md&download=1")
    assert a.status_code == 200 and "markdown" in a.headers["content-type"] and "veracity-TEST.md" in a.headers["content-disposition"]
    assert "text/html" in c.get("/api/report/TEST?format=html").headers["content-type"]
    assert c.get("/api/report/TEST?format=pdf").status_code == 400
    assert c.get("/api/report/BAD%20SYM").status_code == 400
    assert c.get("/api/report/ZZZZ").status_code == 404
    _ = (CacheService, make_ttl, EvidenceService, ResearchService)
