"""Ports of backend/test search and news tests."""
import re
from types import SimpleNamespace

from app import logger
from app.rss import parse_rss
from app.services.news import aliases_for, create_company_news, create_market_news, relevant
from app.services.search import listing_rank, norm_name, search

logger._sink["write"] = lambda line: None


# ------------------------------------------------------------------ search
def L(symbol, shortname, quote_type="EQUITY", exch="X"):
    return {"symbol": symbol, "shortname": shortname, "quoteType": quote_type, "exchDisp": exch}


def fake(listings, quotes):
    async def search_listings(query, quotes_count=15, news_count=0):
        return {"quotes": listings, "news": []}

    async def quotes_fn(syms):
        return [q for q in quotes if q["symbol"] in syms]
    return SimpleNamespace(search_listings=search_listings, quotes=quotes_fn)


def test_norm_name_and_rank():
    assert norm_name("NVIDIA Corporation") == "nvidia" and norm_name("NVIDIA CORP.                  R") == "nvidia" and norm_name("NVIDIA CDR (CAD HEDGED)") == "nvidia"
    assert listing_rank("AAPL") < listing_rank("TMPV.NS") < listing_rank("TMPV.BO") < listing_rank("AAPL.TO")


async def test_search_cleanup_and_collapse():
    p = fake([L("AAPL.TO", "APPLE CDR (CAD HEDGED)", "EQUITY", "Toronto"), L("AAPL", "Apple Inc.", "EQUITY", "NASDAQ"), L("SAAPL=F", "Apple Inc Stock Futures", "FUTURE"),
              L("RELIANCE-USD", "Reliance", "CRYPTOCURRENCY"), {"quoteType": "EQUITY"}, {"symbol": "NONAME", "quoteType": "EQUITY"}, L("APLE", "Apple Hospitality REIT, Inc.", "EQUITY", "NYSE")],
             [{"symbol": "AAPL", "currency": "USD", "exchange": "NasdaqGS", "price": 1, "changePercent": 0}, {"symbol": "AAPL.TO", "currency": "CAD", "exchange": "Toronto", "price": 2},
              {"symbol": "APLE", "currency": "USD", "exchange": "NYSE", "price": 3}])
    res = (await search(p, "apple"))["results"]
    assert [r["symbol"] for r in res] == ["AAPL", "APLE"] and res[0]["exchange"] == "NASDAQ" and res[0]["currency"] == "USD" and [a["symbol"] for a in res[0]["alsoListedOn"]] == ["AAPL.TO"]


async def test_search_nse_bse_collapse_and_hint():
    p = fake([L("TMPV.BO", "TATA MOTORS PASSENGER VEHICLES", "EQUITY", "Bombay"), L("TMPV.NS", "TATA MOTORS PASS VEH LTD", "EQUITY", "NSE"), L("TMCV.NS", "TATA MOTORS LIMITED", "EQUITY", "NSE")], [])
    out = await search(p, "tata motors")
    assert sorted(r["symbol"] for r in out["results"]) == ["TMCV.NS", "TMPV.NS"]
    assert next(r for r in out["results"] if r["symbol"] == "TMPV.NS")["alsoListedOn"][0]["symbol"] == "TMPV.BO"
    assert re.search(r"TMPV.*TMCV", out["hints"][0])


async def test_search_exact_first_etf_allowed_index_on_request():
    p = fake([L("SPYG", "SPDR Portfolio S&P 500 Growth ETF", "ETF"), L("SPY", "SPDR S&P 500 ETF Trust", "ETF"), L("^GSPC", "S&P 500", "INDEX")], [])
    a = await search(p, "SPY")
    assert a["results"][0]["symbol"] == "SPY" and not any(r["symbol"] == "^GSPC" for r in a["results"])
    b = await search(p, "SPY", types=("equity", "etf", "index"))
    assert any(r["symbol"] == "^GSPC" for r in b["results"])


# ------------------------------------------------------------------ news
RSS = """<?xml version="1.0"?><rss><channel><title>x</title>
<item><title>Tata Motors shares jump 3% on JLR update - Mint</title><link>https://news.google.com/rss/articles/AAA</link><pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate><source url="https://mint.com">Mint</source></item>
<item><title><![CDATA[Reliance &amp; Tata Motors: what to watch - ET]]></title><link>https://news.google.com/rss/articles/BBB</link><pubDate>Fri, 11 Dec 2026 08:00:00 GMT</pubDate><source url="https://et.com">ET</source><description>&lt;script&gt;alert(1)&lt;/script&gt;</description></item>
<item><title>Evil item</title><link>javascript:alert(1)</link><pubDate>Fri, 11 Dec 2026 08:00:00 GMT</pubDate></item>
<item><title>No link item</title></item>
<item><title>Top Gainers &amp; Losers Today</title><link>https://news.google.com/rss/articles/CCC</link><pubDate>garbage</pubDate></item>
</channel></rss>"""


def test_rss_parser():
    items = parse_rss(RSS)
    assert [i["title"] for i in items] == ["Tata Motors shares jump 3% on JLR update", "Reliance & Tata Motors: what to watch", "Top Gainers & Losers Today"]
    assert items[0]["publisher"] == "Mint" and items[0]["publishedAt"] == "2026-12-11T10:00:00.000Z" and items[2]["publishedAt"] is None
    assert not any("javascript:" in i["link"] for i in items)


def test_rss_parser_robust():
    assert parse_rss(None) == [] and parse_rss("<html>not rss</html>") == [] and parse_rss("<item><title>a</title><link>https://x.y</link>") == []
    big = "<item><title>t</title><link>https://a.b/" + "x" * 100 + "</link></item>"
    assert isinstance(parse_rss("<rss><channel>" + big * 3000 + "</channel></rss>", 5), list)
    # an XML entity bomb is refused (parser error -> empty list), never expanded
    bomb = '<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;"><!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">]><rss><channel><item><title>&c;</title><link>https://x.y</link></item></channel></rss>'
    out = parse_rss(bomb)
    assert out == [] or all(len(i["title"]) < 5000 for i in out)


def test_aliases_and_relevance():
    a = aliases_for("TMPV.NS", "Tata Motors Passenger Vehicles Limited", "TATA MOTORS PASS VEH LTD")
    assert "Tata Motors Passenger Vehicles" in a and "Tata Motors" in a
    assert relevant("Tata Motors shares jump", a) and not relevant("Top Gainers & Losers Today", a)
    assert "TCS" in aliases_for("TCS.BO", "Tata Consultancy Services Limited")


def fake_tavily(articles, fail=False):
    async def s(q):
        return {"status": "unavailable", "reason": "401"} if fail else {"status": "ok", "articles": articles}
    return SimpleNamespace(search=s)


def yahoo(items, calls=None):
    async def n(q, count=20):
        if calls is not None:
            calls.append(q)
        return items
    return SimpleNamespace(news=n)


def fetch_of(text=None, exc=None, counter=None):
    async def f(url):
        if counter is not None:
            counter.append(url)
        if exc:
            raise exc
        return text
    return f


async def test_india_merged_deduped_newest_first_no_yahoo():
    calls = []
    tav = fake_tavily([{"title": "Tata Motors shares jump 3% on JLR update", "url": "https://t.example/1", "publishedDate": "2026-12-11T09:00:00Z", "content": "text body"},
                       {"title": "Tata Motors Q2 results beat", "url": "https://t.example/2", "publishedDate": "2026-12-11T12:00:00Z", "content": "more text"}])
    news = create_company_news(yahoo([], calls), tav, fetch_of(RSS))
    env = await news("TMPV.NS", {"longName": "Tata Motors Passenger Vehicles Limited"})
    assert env["status"] == "ok" and calls == []
    titles = [i["title"] for i in env["data"]["items"]]
    assert len([t for t in titles if re.search(r"jump 3%", t)]) == 1 and not any("Top Gainers" in t for t in titles)
    assert any(i["source"] == "tavily" and i["snippet"] for i in env["data"]["items"])
    from app.util import parse_ms
    dates = [parse_ms(i["publishedAt"]) or 0 for i in env["data"]["items"]]
    assert dates == sorted(dates, reverse=True)


async def test_us_tavily_only_when_yahoo_short():
    many = [{"title": f"Apple headline {i}", "url": f"https://y/{i}", "publisher": "Y", "publishedAt": f"2026-12-11T1{i}:00:00Z"} for i in range(6)]
    n = {"v": 0}

    async def s(q):
        n["v"] += 1
        return {"status": "ok", "articles": []}
    tav = SimpleNamespace(search=s)
    await create_company_news(yahoo(many), tav, fetch_of(""))("AAPL", {"longName": "Apple Inc."})
    assert n["v"] == 0
    await create_company_news(yahoo(many[:2]), tav, fetch_of(""))("AAPL", {"longName": "Apple Inc."})
    assert n["v"] == 1


async def test_partial_and_unavailable():
    p = await create_company_news(yahoo([]), fake_tavily([], True), fetch_of(RSS))("TMPV.NS", {"longName": "Tata Motors Limited"})
    assert p["status"] == "partial" and p["missing"] == ["tavily"] and len(p["data"]["items"]) >= 1
    u = await create_company_news(yahoo([]), fake_tavily([], True), fetch_of(exc=RuntimeError("boom")))("TMPV.NS", {"longName": "Tata Motors Limited"})
    assert u["status"] == "unavailable" and u["data"] is None and re.search(r"google-news.*tavily|tavily.*google-news", u["reason"])


async def test_google_can_be_switched_off():
    fetched = []
    await create_company_news(yahoo([]), fake_tavily([]), fetch_of(RSS, counter=fetched), google_enabled=False)("RELIANCE.NS", {"longName": "Reliance Industries Limited"})
    assert fetched == []


async def test_tavily_rfc822_dates_normalised():
    news = create_company_news(yahoo([]), fake_tavily([{"title": "Reliance results", "url": "https://t/1", "publishedDate": "Fri, 11 Dec 2026 13:00:00 GMT", "content": "x"},
                                                       {"title": "Reliance undated", "url": "https://t/2", "publishedDate": "soon", "content": "x"}]), fetch_of(""))
    env = await news("RELIANCE.NS", {"longName": "Reliance Industries Limited"})
    by = {i["title"]: i for i in env["data"]["items"]}
    assert by["Reliance results"]["publishedAt"] == "2026-12-11T13:00:00.000Z" and by["Reliance undated"]["publishedAt"] is None


async def test_market_news_by_region():
    calls = {"y": 0, "g": 0}

    async def ynews(q, count=20):
        calls["y"] += 1
        return [{"id": "1", "title": "Wall St rallies", "url": "https://y.example/1", "publisher": "Reuters", "publishedAt": "2026-12-11T10:00:00Z", "relatedTickers": ["AAPL"]}]

    async def fetch(url):
        calls["g"] += 1
        return RSS
    tav = fake_tavily([{"title": "Sensex ends higher", "url": "https://t.example/s", "publishedDate": "2026-12-11T09:00:00Z", "content": "Markets closed higher."}])
    mk = lambda **o: create_market_news(SimpleNamespace(news=ynews), tav, fetch, **o)  # noqa: E731
    us = await mk()("us")
    assert [i["source"] for i in us["data"]["items"]] == ["yahoo"] and calls["g"] == 0
    india = await mk()("india")
    assert calls["y"] == 1
    g = [i for i in india["data"]["items"] if i["source"] == "google-news"]
    assert g and all(i["snippet"] is None for i in g) and any(i["source"] == "tavily" and i["snippet"] for i in india["data"]["items"]) and india["status"] == "ok"


async def test_market_news_india_switches_and_failures():
    prov = SimpleNamespace(news=yahoo([]).news)
    off = await create_market_news(prov, fake_tavily([{"title": "Sensex up", "url": "https://t.example/s", "content": "x"}]), fetch_of(exc=RuntimeError("must not be called")), google_enabled=False)("india")
    assert list(dict.fromkeys(i["source"] for i in off["data"]["items"])) == ["tavily"]
    part = await create_market_news(prov, fake_tavily([], True), fetch_of(RSS))("india")
    assert part["status"] == "partial" and part["missing"] == ["tavily"]
    none = await create_market_news(prov, fake_tavily([], True), fetch_of(exc=RuntimeError("down")))("india")
    assert none["status"] == "unavailable"
