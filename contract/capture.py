"""Capture golden responses from a running backend (default :5000; the committed golden files were captured from the original Node backend, tag node-final).
Usage: python contract/capture.py [BASE_URL]   -> contract/golden/*.json
Volatile fields (timestamps, live prices) are NOT stripped here; the contract tests decide what to compare.
The LLM-backed endpoints (analysis?narrative=1, ask) are not captured (cost); research/evidence are captured without narrative."""
import json, sys, pathlib, urllib.parse, httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:5000").rstrip("/")
OUT = pathlib.Path(__file__).parent / "golden"; OUT.mkdir(exist_ok=True)
SYMS = ["AAPL", "MSFT", "NVDA", "JPM", "TMPV.NS", "RELIANCE.NS", "HDFCBANK.NS", "ZZZZNOTREAL"]
RANGES = ["1D", "5D", "1M", "6M", "YTD", "1Y", "5Y", "MAX"]

def paths():
    yield "healthz", "/healthz"
    yield "market_indices", "/api/market/indices"
    yield "market_movers_us_gainers", "/api/market/movers/list?region=us&kind=gainers"
    yield "market_movers_india_gainers", "/api/market/movers/list?region=india&kind=gainers"
    yield "market_news_us", "/api/market/news/feed?region=us"
    yield "market_news_india", "/api/market/news/feed?region=india"
    yield "search_apple", "/api/company/search?q=apple"
    yield "search_tata", "/api/company/search?q=tata"
    yield "search_spy", "/api/company/search?q=spy"
    yield "quotes_batch", "/api/quotes?symbols=AAPL,MSFT,TMPV.NS"
    for s in SYMS:
        q = urllib.parse.quote(s)
        for part in ("stats", "about", "news", "peers", "evidence"):
            yield f"{s}.{part}", f"/api/stocks/{q}/{part}"
        for kind in ("income", "balance", "cashflow"):
            for period in ("annual", "quarterly"):
                yield f"{s}.statements.{kind}.{period}", f"/api/stocks/{q}/statements?type={kind}&period={period}"
        for r in RANGES:
            yield f"{s}.chart.{r}", f"/api/stocks/{q}/chart?range={r}"
    yield "statements_bad_type", "/api/stocks/AAPL/statements?type=foo"
    yield "bad_symbol", "/api/stocks/%24%24%24/stats"
    yield "not_found_route", "/api/nope"

def main():
    with httpx.Client(timeout=90) as c:
        n = 0
        for name, p in paths():
            try:
                r = c.get(BASE + p)
                body = r.json() if "json" in r.headers.get("content-type", "") else r.text
                rec = {"path": p, "status": r.status_code, "body": body}
            except Exception as e:  # keep going; the gap is recorded
                rec = {"path": p, "status": None, "error": str(e)[:200]}
            (OUT / (name.replace("/", "_") + ".json")).write_text(json.dumps(rec, indent=1, ensure_ascii=False), "utf-8")
            n += 1; print(rec["status"], p)
        print("captured", n)

if __name__ == "__main__":
    main()
