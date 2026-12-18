"""Stock-level services wired from the provider: company news, market news, peers. Port of services/stockData.service.js."""
import time

import httpx

from ..freshness import to_view
from ..util import iso_now
from .news import create_company_news, create_market_news

UA = "Mozilla/5.0 (compatible; VeracityBot/1.0)"


async def fetch_text(url):
    async with httpx.AsyncClient(follow_redirects=True) as c:
        r = await c.get(url, timeout=10, headers={"User-Agent": UA})
        r.raise_for_status()
        if len(r.content) > 3_000_000:
            raise ValueError("response too large")
        return r.text


class StockData:
    def __init__(self, provider, tavily, cache, ttl, universe, google_enabled=True, fetch=fetch_text):
        self.provider, self.cache, self.ttl, self.universe = provider, cache, ttl, universe
        self.company_news = create_company_news(provider, tavily, fetch, google_enabled)
        self.market_news = create_market_news(provider, tavily, fetch, google_enabled)

    async def market_news_for(self, region):
        return await self.cache.wrap(f"mnews2:{region}", self.ttl["news"], lambda: self.market_news(region), should_cache=lambda v: bool(v) and v.get("status") != "unavailable")

    async def news_for(self, symbol):
        async def load():
            async def names_fn():
                try:
                    s = await self.provider.get_quote_summary(symbol, ["price"])
                    p = s.get("price") or {}
                    return {"longName": p.get("longName") or None, "shortName": p.get("shortName") or None}
                except Exception as e:
                    if getattr(e, "code", None) == "NOT_FOUND":
                        raise
                    return {}
            names = await self.cache.wrap(f"names:{symbol}", self.ttl["about"], names_fn)
            return await self.company_news(symbol, names)
        return await self.cache.wrap(f"cnews:{symbol}", self.ttl["companyNews"], load)

    async def peers_for(self, symbol):
        lst = await self.cache.wrap(f"peers:{symbol}", self.ttl["peers"], lambda: self.universe.peers(symbol, 5), should_cache=lambda v: bool(v) and v.get("status") == "ok")
        if lst["status"] != "ok":
            return {"data": None, "status": "unavailable", "provider": "yahoo", "fetchedAt": iso_now(), "asOf": None, "reason": lst.get("reason")}
        quotes = []
        try:
            syms = [p["symbol"] for p in lst["peers"]]
            fetched = time.time() * 1000

            async def load():
                return [to_view(q, fetched) for q in await self.provider.quotes(syms)]
            quotes = await self.cache.wrap(f"peerq:{','.join(syms)}", self.ttl["quoteSnapshot"], load)
        except Exception:
            pass
        by = {q["symbol"]: q for q in quotes}
        peers = [{**p, "price": (by.get(p["symbol"]) or {}).get("price"), "changePercent": (by.get(p["symbol"]) or {}).get("changePercent"), "pe": (by.get(p["symbol"]) or {}).get("pe"),
                  "currency": (by.get(p["symbol"]) or {}).get("currency") or p.get("currency")} for p in lst["peers"]]
        out = {"data": {"symbol": symbol.upper(), "target": lst["target"], "matchLevel": lst["matchLevel"], "basis": lst["basis"], "universeReviewed": lst["universeReviewed"], "peers": peers},
               "status": "ok" if quotes else "partial", "provider": "yahoo", "fetchedAt": iso_now(), "asOf": None}
        if not quotes:
            out["missing"] = ["prices"]
        return out
