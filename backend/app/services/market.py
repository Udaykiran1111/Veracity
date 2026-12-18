"""Market-wide data (indices, movers, news) from Yahoo Finance only. Lists of symbols are CONFIGURATION (which indices to show), never data.
Anything Yahoo cannot provide is reported as {unavailable: true, reason}: no substitutes. Port of services/market.service.js."""
import asyncio
import json
from pathlib import Path

from ..errors import ProviderError
from ..freshness import to_view

DATA = Path(__file__).resolve().parent.parent / "data" / "universes"
INDEX_SETS = {"us": ["^GSPC", "^IXIC", "^DJI", "^RUT"], "india": ["^NSEI", "^BSESN", "^NSEBANK"], "global": ["^FTSE", "^N225", "^HSI", "^GDAXI", "^FCHI"]}
EXTRA_SETS = {"commodities": ["GC=F", "SI=F", "CL=F", "BZ=F", "NG=F", "HG=F"], "forex": ["USDINR=X", "EURUSD=X", "GBPUSD=X", "USDJPY=X", "USDCAD=X"], "crypto": ["BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "DOGE-USD"]}
FEATURED = ["MSFT", "AAPL", "NVDA", "META", "AMZN", "GOOGL", "TSLA", "NFLX"]
NO_REGION_MOVERS = "Yahoo Finance provides no gainers/losers/most-active screener for this region (US only). See Docs/DATA_COVERAGE.md."


def _load(n):
    return json.loads((DATA / f"{n}.json").read_text("utf-8"))


def legacy(v):
    return {**v, "companyName": v["name"], "changesPercentage": v["changePercent"], "image": None}


class MarketService:
    def __init__(self, provider, cache, ttl):
        self.yahoo, self.cache, self.ttl = provider, cache, ttl
        self.nifty50, self.nifty_next50 = _load("nifty50"), _load("niftynext50")

    async def quote_views(self, symbols):
        import time
        fetched = time.time() * 1000
        rows = await self.yahoo.quotes(symbols)
        by = {q["symbol"].upper(): to_view(q, fetched) for q in rows}
        return [by[s.upper()] for s in symbols if s.upper() in by]

    async def get_indices(self, region="us"):
        sset = INDEX_SETS.get(region)
        if not sset:
            e = ProviderError("BAD_REQUEST", f'Unknown region "{region}"')
            e.http_status = 400
            raise e
        indices = await self.cache.wrap(f"indices:{region}", self.ttl["indices"], lambda: self.quote_views(sset))
        found = {i["symbol"] for i in indices}
        return {"region": region, "indices": indices, "unavailable": [s for s in sset if s not in found], "source": "Yahoo Finance"}

    async def get_movers_by_kind(self, kind="gainers", region="us"):
        reg = str(region).lower()
        if reg == "india":
            return await self.get_india_movers(kind)
        if reg != "us":
            return {"kind": kind, "region": region, "unavailable": True, "reason": NO_REGION_MOVERS, "quotes": []}

        async def load():
            import time
            fetched = time.time() * 1000
            return [to_view(q, fetched) for q in await self.yahoo.screener(kind, 10)]
        quotes = await self.cache.wrap(f"movers:{kind}", self.ttl["movers"], load)
        return {"kind": kind, "region": "us", "quotes": quotes, "source": "Yahoo Finance"}

    async def get_india_movers(self, kind):
        symbols = list(dict.fromkeys(self.nifty50["symbols"] + self.nifty_next50["symbols"]))
        views = await self.cache.wrap("india:universe-quotes", self.ttl["movers"], lambda: self.quote_views(symbols))
        usable = [v for v in views if v["price"] is not None]
        if kind == "gainers":
            ranked = sorted([v for v in usable if (v["changePercent"] or 0) > 0], key=lambda v: -v["changePercent"])
        elif kind == "losers":
            ranked = sorted([v for v in usable if (v["changePercent"] or 0) < 0], key=lambda v: v["changePercent"])
        else:
            ranked = sorted([v for v in usable if v["volume"] is not None], key=lambda v: -(v["volume"] * v["price"]))
        closed = bool(usable) and all(v["state"] == "closed" for v in usable)
        extra = " Most active = highest traded value (price x volume)." if kind == "active" else ""
        return {"kind": kind, "region": "india", "quotes": ranked[:10], "source": "Yahoo Finance",
                "basis": f"Ranked from {len(usable)} of {len(symbols)} Nifty 50 + Nifty Next 50 constituents (config lists, last reviewed {self.nifty50['lastReviewed']}); not an official NSE list.{extra}",
                "sessionClosed": closed}

    async def get_news_feed(self, query="stock market", count=20):
        return await self.cache.wrap(f"mnews:{query}:{count}", self.ttl["news"], lambda: self.yahoo.news(query, count))

    # ---- legacy shapes (kept for API compatibility) ----
    async def get_overview(self):
        return [legacy(v) for v in (await self.get_indices("us"))["indices"]]

    async def get_movers(self):
        try:
            g, l_, a = await asyncio.gather(*[self.get_movers_by_kind(k) for k in ("gainers", "losers", "active")])
            data = {"gainers": [legacy(x) for x in g["quotes"]], "losers": [legacy(x) for x in l_["quotes"]], "active": [legacy(x) for x in a["quotes"]]}
            if not data["gainers"] and not data["losers"] and not data["active"]:
                return {**data, "unavailable": True, "reason": "Movers data unavailable from provider"}
            return data
        except Exception:
            return {"gainers": [], "losers": [], "active": [], "unavailable": True, "reason": "Movers data unavailable from provider"}

    async def get_news(self):
        try:
            items = await self.get_news_feed("stock market", 20)
            return [{"title": n["title"], "source": n["publisher"] or "Yahoo Finance", "url": n["url"], "publishedDate": n["publishedAt"], "content": "", "imageUrl": n.get("thumbnail") or ""} for n in items]
        except Exception:
            return []

    async def get_snapshot(self):
        allsyms = INDEX_SETS["us"] + INDEX_SETS["india"] + INDEX_SETS["global"] + EXTRA_SETS["commodities"] + EXTRA_SETS["forex"] + EXTRA_SETS["crypto"]
        try:
            views = await self.cache.wrap("snapshot", self.ttl["indices"], lambda: self.quote_views(allsyms))

            def pick(sset):
                return [legacy(v) for v in (next((x for x in views if x["symbol"] == s), None) for s in sset) if v]
            return {"us": pick(INDEX_SETS["us"]), "indian": pick(INDEX_SETS["india"]), "global": pick(INDEX_SETS["global"]), "commodities": pick(EXTRA_SETS["commodities"]),
                    "forex": pick(EXTRA_SETS["forex"]), "crypto": pick(EXTRA_SETS["crypto"])}
        except Exception:
            return {"us": [], "indian": [], "global": [], "commodities": [], "forex": [], "crypto": [], "unavailable": True}

    async def get_trending(self):
        try:
            views = await self.cache.wrap("featured", self.ttl["indices"], lambda: self.quote_views(FEATURED))

            async def chart(v):
                try:
                    return await self.cache.wrap(f"chart:{v['symbol']}:1M", self.ttl["daily"], lambda: self.yahoo.get_chart_ohlcv(v["symbol"], "1M"))
                except Exception:
                    return None
            charts = await asyncio.gather(*[chart(v) for v in views])
            out = []
            for v, c in zip(views, charts, strict=True):
                pts = (c or {}).get("points") or []
                out.append({"symbol": v["symbol"], "companyName": v["name"], "image": None, "sector": None, "marketCap": v["marketCap"], "price": v["price"], "change": v["changePercent"],
                            "trendUp": (v["changePercent"] or 0) >= 0, "chart": [{"date": p["t"][:10], "price": p["c"]} for p in pts]})
            return out
        except Exception:
            return []

    async def get_earnings(self):
        return []
