"""Company news chain:
   US / other: Yahoo news by ticker -> Tavily only if Yahoo returns < 5 items (adds article text)
   India (.NS/.BO): Google News RSS (headlines) + Tavily (article text).
Every item records its source; failures of one source never hide the others; nothing is invented. Also market-wide news by region."""
import asyncio
import re
from urllib.parse import quote, urlparse

from .. import logger as log
from ..providers.envelope import ok, partial, unavailable
from ..rss import parse_rss
from ..util import iso_ms, parse_ms, truthy

LEGAL = re.compile(r"\b(limited|ltd\.?|inc\.?|incorporated|corporation|corp\.?|plc|co\.?|company|holdings|n\.?v\.?|s\.?a\.?|ag)\b\.?", re.I)


def is_india(s): return bool(re.search(r"\.(NS|BO)$", s, re.I))
def bare(s): return re.sub(r"\.[A-Z]+$", "", str(s).upper())
def enc(s): return quote(s, safe="-_.!~*'()")


def aliases_for(symbol, long_name=None, short_name=None):
    out = []

    def add(x):
        if x not in out:
            out.append(x)

    def clean(n):
        return re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9&' -]", " ", LEGAL.sub(" ", str(n or "")))).strip()
    full = clean(long_name) or clean(short_name)
    if full:
        add(full)
        words = full.split(" ")
        if len(words) > 2:
            add(" ".join(words[:2]))
        if len(words[0]) >= 6:
            add(words[0])
    b = bare(symbol)
    if len(b) >= 3 and not re.match(r"^\d", b):
        add(b)
    return [a for a in out if len(a) >= 3]


def norm_title(t): return re.sub(r"[^a-z0-9]+", " ", str(t).lower()).strip()[:70]
def relevant(title, aliases): return any(a.lower() in str(title).lower() for a in aliases)


def merge(lists, max_items=20):
    seen, out = set(), []
    for n in [x for lst in lists for x in lst]:
        if n.get("title") and n.get("url") and norm_title(n["title"]) not in seen:
            seen.add(norm_title(n["title"]))
            out.append(n)
    out.sort(key=lambda n: -(parse_ms(n.get("publishedAt")) or 0))
    return out[:max_items]


def _host(url):
    try:
        return re.sub(r"^www\.", "", urlparse(url).hostname or "") or None
    except Exception:
        return None


def _iso(d):
    t = parse_ms(d) if d else None
    return iso_ms(t) if t is not None else None


def _tavily_items(r, with_text=False):
    out = []
    for a in r["articles"]:
        it = {"title": a["title"], "url": a["url"], "publisher": _host(a["url"]), "publishedAt": _iso(a.get("publishedDate")), "source": "tavily",
              "snippet": (a.get("content") or "")[:280] or None}
        if with_text:
            it["text"] = (a.get("content") or "")[:1800] or None
        out.append(it)
    return out


class _Tracker:
    def __init__(self, now, scope):
        self.tried, self.now, self.scope = [], now, scope

    async def run(self, label, fn):
        t0 = self.now()
        try:
            items = await fn()
            self.tried.append({"source": label, "ok": True, "count": len(items), "ms": self.now() - t0})
            return items
        except Exception as e:
            self.tried.append({"source": label, "ok": False, "error": str(e)[:100], "ms": self.now() - t0})
            log.warn("news.source_failed", source=label, scope=self.scope, error=str(e)[:160])
            return []


def create_company_news(provider, tavily, fetch_text, google_enabled=True, now=None):
    import time
    now = now or (lambda: time.time() * 1000)

    async def from_yahoo(symbol):
        return [{"title": n["title"], "url": n["url"], "publisher": n["publisher"], "publishedAt": n["publishedAt"], "source": "yahoo", "snippet": None} for n in await provider.news(symbol, 15)]

    async def from_google(symbol, aliases):
        q = f'"{aliases[0]}" (stock OR shares OR results) when:14d'
        india = is_india(symbol)
        url = f"https://news.google.com/rss/search?q={enc(q)}&hl={'en-IN' if india else 'en-US'}&gl={'IN' if india else 'US'}&ceid={'IN:en' if india else 'US:en'}"
        xml = await fetch_text(url)
        return [{"title": i["title"], "url": i["link"], "publisher": i["publisher"], "publishedAt": i["publishedAt"], "source": "google-news", "snippet": None}
                for i in parse_rss(xml, 100) if relevant(i["title"], aliases)][:15]

    async def from_tavily(name):
        r = await tavily.search(f"{name} stock news")
        if r["status"] != "ok":
            raise RuntimeError(r.get("reason") or "tavily unavailable")
        return _tavily_items(r, with_text=True)

    async def company_news(symbol, names=None):
        names = names or {}
        sym = symbol.upper()
        aliases = aliases_for(sym, names.get("longName"), names.get("shortName"))
        name_for_search = aliases[0] if aliases else bare(sym)
        tr = _Tracker(now, f"company:{sym}")
        if is_india(sym):
            async def noop():
                return []
            lists = await asyncio.gather(tr.run("google-news", lambda: from_google(sym, aliases)) if google_enabled else noop(), tr.run("tavily", lambda: from_tavily(name_for_search)))
        else:
            y = await tr.run("yahoo", lambda: from_yahoo(sym))
            extra = await tr.run("tavily", lambda: from_tavily(name_for_search)) if len(y) < 5 else []
            lists = [y, extra]
        items = merge(list(lists))
        failed = [t for t in tr.tried if not t["ok"]]
        data = {"symbol": sym, "items": items, "sources": tr.tried, "aliases": aliases}
        if not items:
            return unavailable(f"No news available ({', '.join(f['source'] for f in failed)} failed)" if failed else "No recent news found")
        newest = next((i["publishedAt"] for i in items if i.get("publishedAt")), None)
        return partial(data, [f["source"] for f in failed], asOf=newest) if failed else ok(data, asOf=newest)
    return company_news


def create_market_news(provider, tavily, fetch_text, google_enabled=True, now=None):
    import time
    now = now or (lambda: time.time() * 1000)

    async def market_news(region="us"):
        tr = _Tracker(now, f"market:{region}")
        if region == "india":
            async def google():
                q = '(Sensex OR Nifty OR "Indian stock market") when:3d'
                xml = await fetch_text(f"https://news.google.com/rss/search?q={enc(q)}&hl=en-IN&gl=IN&ceid=IN:en")
                return [{"title": i["title"], "url": i["link"], "publisher": i["publisher"], "publishedAt": i["publishedAt"], "source": "google-news", "snippet": None} for i in parse_rss(xml, 40)][:15]

            async def tav():
                r = await tavily.search("Indian stock market Sensex Nifty news today")
                if r["status"] != "ok":
                    raise RuntimeError(r.get("reason") or "tavily unavailable")
                return _tavily_items(r)

            async def noop():
                return []
            lists = await asyncio.gather(tr.run("google-news", google) if google_enabled else noop(), tr.run("tavily", tav))
        else:
            async def yahoo():
                return [{"id": n["id"], "title": n["title"], "url": n["url"], "publisher": n["publisher"], "publishedAt": n["publishedAt"], "source": "yahoo", "snippet": None,
                         "relatedTickers": n["relatedTickers"]} for n in await provider.news("stock market", 20)]
            lists = [await tr.run("yahoo", yahoo)]
        items = merge(list(lists), 20)
        failed = [t for t in tr.tried if not t["ok"]]
        data = {"region": region, "items": items, "sources": tr.tried}
        if not items:
            return unavailable(f"No news available ({', '.join(f['source'] for f in failed)} failed)" if failed else "No recent news found")
        newest = next((i["publishedAt"] for i in items if i.get("publishedAt")), None)
        return partial(data, [f["source"] for f in failed], asOf=newest) if failed else ok(data, asOf=newest)
    return market_news


_ = truthy
