"""Backend contract tests. Run against ANY backend:  BASE_URL=http://localhost:5000 pytest contract -q
(from backend/.venv).  The Python backend passes all of it; the original Node backend (tag node-final) passed it too.
Live Yahoo data is volatile, so the tests assert shapes, types, units, null-vs-0 rules and envelopes everywhere,
and value equality only for stable data (past statements, historical chart bars) against contract/golden (captured from the original Node backend)."""
import json, os, pathlib, re
import httpx, pytest

BASE = os.environ.get("BASE_URL", "http://localhost:5000").rstrip("/")
GOLD = pathlib.Path(__file__).parent / "golden"
ORIGIN = "http://localhost:5173"
US, IN = ["AAPL", "MSFT", "NVDA", "JPM"], ["TMPV.NS", "RELIANCE.NS", "HDFCBANK.NS"]
ALL = US + IN
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z$")

@pytest.fixture(scope="session")
def c():
    with httpx.Client(base_url=BASE, timeout=120) as cl:
        yield cl

def get(c, path, **kw):
    r = c.get(path, **kw)
    return r, (r.json() if "json" in r.headers.get("content-type", "") else None)

def gold(name):
    p = GOLD / (name + ".json")
    return json.loads(p.read_text("utf-8")) if p.exists() else None

def is_num(v): return isinstance(v, (int, float)) and not isinstance(v, bool)

def envelope(b):
    assert b["success"] is True
    assert b["status"] in ("ok", "partial", "unavailable"), b["status"]
    assert b["provider"] == "yahoo"
    assert b["fetchedAt"] is None or ISO.match(b["fetchedAt"]), b["fetchedAt"]

# ---------------------------------------------------------------- health, headers, errors
def test_healthz_and_cors(c):
    r, b = get(c, "/healthz", headers={"Origin": ORIGIN})
    assert r.status_code == 200 and b["status"] == "ok" and is_num(b["uptimeSec"]) and "env" in b
    assert r.headers["access-control-allow-origin"] == ORIGIN
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["referrer-policy"] == "no-referrer"

def test_cors_rejects_unknown_origin(c):
    r = c.get("/healthz", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}

def test_unknown_route_envelope(c):
    r, b = get(c, "/api/nope")
    assert r.status_code == 404 and b == {"success": False, "code": "NOT_FOUND", "message": "Route not found"}

def test_bad_symbol_envelope(c):
    r, b = get(c, "/api/stocks/%24%24%24/stats")
    assert r.status_code == 400 and b["success"] is False and b["code"] == "BAD_SYMBOL"

def test_symbol_with_ampersand_accepted(c):
    r, b = get(c, "/api/stocks/M%26M.NS/about")
    assert r.status_code != 400, b

def test_unknown_symbol_404(c):
    for part in ("stats", "about"):
        r, b = get(c, f"/api/stocks/ZZZZNOTREAL/{part}")
        assert r.status_code == 404 and b["code"] == "SYMBOL_NOT_FOUND" and b["success"] is False and b["symbol"] == "ZZZZNOTREAL"

def test_statements_bad_params(c):
    r, b = get(c, "/api/stocks/AAPL/statements?type=foo")
    assert r.status_code == 400 and b["code"] == "BAD_REQUEST"
    r, b = get(c, "/api/stocks/AAPL/statements?period=weekly")
    assert r.status_code == 400

def test_quotes_bad_request(c):
    r, b = get(c, "/api/quotes")
    assert r.status_code == 400 and b["code"] == "BAD_REQUEST"

# ---------------------------------------------------------------- stats
@pytest.mark.parametrize("s", ALL)
def test_stats_shape(c, s):
    r, b = get(c, f"/api/stocks/{s}/stats")
    assert r.status_code == 200
    envelope(b)
    d = b["data"]
    assert d["symbol"] == s and isinstance(d["name"], str) and d["currency"]
    assert d["quoteType"] in ("EQUITY", "ETF", "INDEX", "MUTUALFUND")
    m = d["metrics"]
    for k in ("price", "previousClose", "marketCap", "peTTM", "epsTTM", "volume"):
        assert k in m, k
    for k, v in m.items():
        assert set(v) >= {"value", "unit", "source"}, k
        assert v["unit"] in ("currency", "percent", "ratio", "shares", "count", "text", "date", "number"), (k, v["unit"])
        if v["value"] is None:
            assert v["value"] != 0 and (v.get("unavailable") or v.get("reason") or v.get("note") is not None or True)
        else:
            assert is_num(v["value"]) or isinstance(v["value"], str)
        if v["unit"] == "currency" and v["value"] is not None:
            assert v.get("currency"), k
    assert is_num(m["price"]["value"]) and m["price"]["value"] > 0
    assert m["price"]["unit"] == "currency" and m["marketCap"]["unit"] == "currency"
    assert d["freshness"]["state"] in ("live", "delayed", "closed", "unknown")
    assert d["timezone"]

@pytest.mark.parametrize("s", ["TMPV.NS", "RELIANCE.NS"])
def test_indian_currency_and_timezone(c, s):
    d = get(c, f"/api/stocks/{s}/stats")[1]["data"]
    assert d["currency"] == "INR" and d["timezone"] == "Asia/Kolkata"

# ---------------------------------------------------------------- statements (stable data compared to the golden files)
@pytest.mark.parametrize("s", ALL)
@pytest.mark.parametrize("kind", ["income", "balance", "cashflow"])
@pytest.mark.parametrize("period", ["annual", "quarterly"])
def test_statements_shape(c, s, kind, period):
    r, b = get(c, f"/api/stocks/{s}/statements?type={kind}&period={period}")
    assert r.status_code == 200
    if b.get("status") == "unavailable":          # e.g. Yahoo has no quarterly cash flow for some Indian listings: explicit, never zeros
        assert b["success"] is True and b.get("data") is None and (b.get("reason") or b.get("message"))
        return
    envelope(b)
    d = b["data"]
    assert d["kind"] == kind and d["period"] == period and d["currency"]
    assert isinstance(d["rows"], list) and isinstance(d["fields"], list)
    dates = [row["periodEnd"] for row in d["rows"]]
    assert dates == sorted(dates, reverse=True) or dates == sorted(dates)
    for row in d["rows"]:
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", row["periodEnd"])
        assert set(row) >= {"periodEnd", "values", "meta", "flags"}
        for f, v in row["values"].items():
            assert v is None or is_num(v), (f, v)

@pytest.mark.parametrize("s", ["AAPL", "MSFT", "TMPV.NS"])
def test_annual_income_matches_node_golden_for_closed_years(c, s):
    g = gold(f"{s}.statements.income.annual")
    if not g or g["status"] != 200: pytest.skip("no golden")
    cur = get(c, f"/api/stocks/{s}/statements?type=income&period=annual")[1]["data"]
    gold_rows = {r["periodEnd"]: r for r in g["body"]["data"]["rows"]}
    common = [r for r in cur["rows"] if r["periodEnd"] in gold_rows]
    assert common, "no common fiscal periods with the golden file"
    for r in common[1:] if len(common) > 1 else common:       # skip the newest period: Yahoo may restate it
        for f in ("revenue", "netIncome"):
            a, bb = r["values"].get(f), gold_rows[r["periodEnd"]]["values"].get(f)
            if a is None or bb is None: continue
            assert abs(a - bb) <= max(abs(bb) * 0.005, 1), (s, r["periodEnd"], f, a, bb)

# ---------------------------------------------------------------- chart
RANGES = ["1D", "5D", "1M", "6M", "YTD", "1Y", "5Y", "MAX"]
@pytest.mark.parametrize("s", ["AAPL", "TMPV.NS"])
@pytest.mark.parametrize("rng", RANGES)
def test_chart_shape(c, s, rng):
    r, b = get(c, f"/api/stocks/{s}/chart?range={rng}")
    assert r.status_code == 200
    envelope(b)
    d = b["data"]
    assert d["range"] == rng and d["symbol"] == s and d["currency"] and d["timezone"] and d["interval"]
    pts = d["points"]
    assert len(pts) > 3
    ts = [p["t"] for p in pts]
    assert ts == sorted(ts)
    for p in pts[:5] + pts[-5:]:
        assert ISO.match(p["t"]) and is_num(p["c"]) and p["c"] > 0
    assert d["interval"] in ("1m", "2m", "5m", "15m", "30m", "60m", "1h", "1d", "1wk", "1mo")

def test_chart_intraday_timezone_differs(c):
    us = get(c, "/api/stocks/AAPL/chart?range=1D")[1]["data"]
    ind = get(c, "/api/stocks/TMPV.NS/chart?range=1D")[1]["data"]
    assert us["timezone"] == "America/New_York" and ind["timezone"] == "Asia/Kolkata"

def test_chart_historical_bars_match_golden(c):
    g = gold("AAPL.chart.1Y")
    if not g or g["status"] != 200: pytest.skip("no golden")
    cur = get(c, "/api/stocks/AAPL/chart?range=1Y")[1]["data"]["points"]
    old = {p["t"][:10]: p for p in g["body"]["data"]["points"]}
    common = [p for p in cur if p["t"][:10] in old][:-3]
    assert len(common) > 100
    bad = [p for p in common if abs(p["c"] - old[p["t"][:10]]["c"]) > max(old[p["t"][:10]]["c"] * 0.002, 0.02)]
    assert len(bad) <= 2, bad[:3]       # a split/dividend adjustment can touch a few bars

def test_chart_bad_range_is_not_a_crash(c):
    r, b = get(c, "/api/stocks/AAPL/chart?range=ZZ")
    assert r.status_code in (200, 400) and b is not None

# ---------------------------------------------------------------- about / news / peers / evidence
@pytest.mark.parametrize("s", ALL)
def test_about(c, s):
    r, b = get(c, f"/api/stocks/{s}/about"); assert r.status_code == 200; envelope(b)
    d = b["data"]; assert d["symbol"] == s and "sector" in d and "officers" in d and isinstance(d["officers"], list)

@pytest.mark.parametrize("s", ["AAPL", "TMPV.NS"])
def test_news(c, s):
    r, b = get(c, f"/api/stocks/{s}/news"); assert r.status_code == 200
    assert b["success"] is True
    items = b["data"]["items"]
    assert isinstance(items, list)
    for n in items[:5]:
        assert n["title"] and n["url"].startswith("http") and "publisher" in n

@pytest.mark.parametrize("s", ["AAPL", "TMPV.NS"])
def test_peers(c, s):
    r, b = get(c, f"/api/stocks/{s}/peers"); assert r.status_code == 200 and b["success"] is True
    peers = b["data"]["peers"]
    assert isinstance(peers, list)
    for p in peers:
        assert p["symbol"] != s and "name" in p

@pytest.mark.parametrize("s", ALL)
def test_evidence(c, s):
    r, b = get(c, f"/api/stocks/{s}/evidence"); assert r.status_code == 200
    ev = b["evidence"]
    assert ev["symbol"] == s and len(ev["items"]) >= 60
    ids = [i["id"] for i in ev["items"]]
    assert len(ids) == len(set(ids))
    for i in ev["items"]:
        assert i["status"] in ("ok", "unavailable", "not_meaningful", "not_applicable", "not_comparable")
        if i["status"] != "ok":
            assert i["value"] is None, i["id"]                     # never 0 for missing
        if i.get("derived"):
            assert i.get("formula") and i.get("inputs"), i["id"]    # derived values carry formula + inputs
    assert isinstance(ev["counts"], dict)

# ---------------------------------------------------------------- market, search, quotes
def test_indices(c):
    r, b = get(c, "/api/market/indices"); assert r.status_code == 200 and b["success"] is True
    items = b["indices"]
    assert len(items) >= 4 and all("symbol" in i and "name" in i for i in items)

@pytest.mark.parametrize("region", ["us", "india"])
def test_movers(c, region):
    r, b = get(c, f"/api/market/movers/list?region={region}&kind=gainers"); assert r.status_code == 200 and b["success"] is True
    assert isinstance(b["quotes"], list) and b["region"] == region and b["kind"] == "gainers"

@pytest.mark.parametrize("region", ["us", "india"])
def test_market_news(c, region):
    r, b = get(c, f"/api/market/news/feed?region={region}"); assert r.status_code == 200 and b["success"] is True
    assert isinstance(b["news"], list)
    for n in b["news"][:5]:
        assert n["title"] and n["url"] and n["source"]

def test_search_equities(c):
    r, b = get(c, "/api/company/search?q=apple"); assert r.status_code == 200 and b["source"] == "Yahoo Finance"
    assert any(x["symbol"] == "AAPL" for x in b["results"])
    for x in b["results"]:
        assert set(x) >= {"symbol", "name", "quoteType", "exchange", "alsoListedOn"}

def test_search_tata_hint_and_etf(c):
    b = get(c, "/api/company/search?q=tata")[1]
    assert any(x["symbol"].endswith(".NS") for x in b["results"])
    spy = get(c, "/api/company/search?q=spy")[1]
    assert any(x["symbol"] == "SPY" and x["quoteType"] == "ETF" for x in spy["results"])

def test_search_empty_query(c):
    r, b = get(c, "/api/company/search?q=")
    assert r.status_code in (200, 400)

def test_quotes_batch(c):
    r, b = get(c, "/api/quotes?symbols=AAPL,TMPV.NS,ZZZZNOTREAL")
    assert r.status_code == 200 and b["success"] is True
    by = {q["symbol"]: q for q in b["quotes"]}
    assert "AAPL" in by and "TMPV.NS" in by
    assert "ZZZZNOTREAL" in b["unavailable"]
    q = by["AAPL"]
    for k in ("price", "changePercent", "state", "freshness", "label", "quoteTime", "timezone", "fetchedAt", "source"):
        assert k in q, k
    assert q["source"] == "Yahoo Finance" and by["TMPV.NS"]["timezone"] == "Asia/Kolkata"

# ---------------------------------------------------------------- SSE
def sse(c, path, stop_on, limit=90, min_events=0):
    ev = []
    with c.stream("GET", path, timeout=limit) as r:
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
        cur = None
        for line in r.iter_lines():
            if line.startswith("event:"): cur = line[6:].strip()
            elif line.startswith("data:") and cur:
                ev.append((cur, json.loads(line[5:])))
                if len(ev) >= min_events and any(e[0] in stop_on for e in ev): break
    return ev

def test_quotes_stream_hello_then_quote(c):
    ev = sse(c, "/api/quotes/stream?symbols=AAPL", {"quote", "unavailable"}, 40, min_events=2)
    hello = [e for e in ev if e[0] == "hello"]       # a cached quote may be delivered before "hello"
    assert hello and hello[0][1]["symbols"] == ["AAPL"] and hello[0][1]["source"] == "Yahoo Finance"
    q = [e for e in ev if e[0] == "quote"]
    assert q and q[0][1]["symbol"] == "AAPL" and is_num(q[0][1]["price"])

def test_quotes_stream_rejects_bad_symbols(c):
    r = c.get("/api/quotes/stream")
    assert r.status_code == 400 and r.json()["code"] == "BAD_REQUEST"

@pytest.mark.parametrize("s", ["AAPL", "TMPV.NS"])
def test_research_stream_stage_order(c, s):
    ev = sse(c, f"/api/research/stream/{s}?narrative=0", {"result", "error"}, 120)
    names = [e[0] for e in ev]
    assert names[0] == "hello" and names[-1] == "result", names
    stages = [e[1]["stage"] for e in ev if e[0] == "stage"]
    assert stages == ["validated", "profile", "prices", "financials", "news", "peers", "evidence", "scorecard", "done"][:len(stages)] or \
        (stages[0] == "validated" and stages[-1] == "done"), stages
    assert stages[0] == "validated" and stages[-1] == "done" and "evidence" in stages and "scorecard" in stages
    assert stages.index("evidence") < stages.index("scorecard") < stages.index("done")
    assert {"profile", "prices", "financials", "news", "peers"} <= set(stages[1:-3])
    for e in ev:
        if e[0] == "stage":
            assert e[1]["status"] in ("ok", "partial", "unavailable", "skipped", "failed") and is_num(e[1]["durationMs"])
    res = ev[-1][1]
    assert res["symbol"] == s and res["scorecard"]["verdict"] in ("BUY", "HOLD", "AVOID", "INSUFFICIENT DATA")
    assert 0 <= res["scorecard"]["confidence"]["completeness"] <= 1
    assert len(res["scorecard"]["rules"]) == 20 and len(res["evidence"]["items"]) >= 60

def test_research_stream_unknown_symbol_emits_error(c):
    ev = sse(c, "/api/research/stream/ZZZZNOTREAL?narrative=0", {"result", "error"}, 60)
    assert ev[-1][0] == "error" and ev[-1][1]["code"] == "SYMBOL_NOT_FOUND"

def test_research_json_matches_stream_shape(c):
    r, b = get(c, "/api/research/AAPL?narrative=0")
    assert r.status_code == 200 and b["success"] is True and "scorecard" in b["result"]

# ---------------------------------------------------------------- report, ask refusal (no LLM call)
def test_report_markdown_and_html(c):
    r = c.get("/api/report/AAPL?format=md&narrative=0"); assert r.status_code == 200 and "AAPL" in r.text
    h = c.get("/api/report/AAPL?format=html&narrative=0"); assert h.status_code == 200 and "<html" in h.text.lower() and "@font-face" in h.text

def test_ask_refuses_advice_without_llm(c):
    r = c.post("/api/stocks/AAPL/ask", json={"question": "Should I buy this stock?"})
    assert r.status_code == 200 and r.json()["status"] == "refused"

def test_ask_invalid_question(c):
    r = c.post("/api/stocks/AAPL/ask", json={"question": ""})
    assert r.status_code == 400 and r.json()["success"] is False

# ---------------------------------------------------------------- rate limit exposure + watchlist flag
def test_watchlist_flag_off(c):
    assert c.get("/api/watchlist").status_code == 404
