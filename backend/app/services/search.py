"""Search cleanup: equities + ETFs by default, no futures/crypto/FX/blank rows, cross-listings collapsed to the primary listing
(others kept in alsoListedOn), exchange + currency shown, plus factual disambiguation hints. Port of services/search.service.js."""
import re

ALLOWED = {"equity": "EQUITY", "etf": "ETF", "index": "INDEX"}
STOP = set("inc incorporated corp corporation ltd limited plc co company the sa ag nv se ordinary shares adr cdr class a b holdings group".split())
SUFFIX_RANK = {"NS": 1, "BO": 2, "L": 3, "T": 3, "HK": 3, "AX": 3, "SI": 3, "KS": 3, "PA": 3, "DE": 4, "TO": 5, "V": 5, "F": 6, "MU": 6, "DU": 6, "HM": 6, "HA": 6, "SG": 6, "BE": 6, "VI": 6, "MX": 6, "IL": 7}
HINTS = [{"when": lambda syms: any(s.startswith("TMPV") for s in syms) and any(s.startswith("TMCV") for s in syms),
          "text": "Tata Motors now trades as two separate listings: TMPV (passenger vehicles) and TMCV (commercial vehicles). Pick the one you want to research."}]


def norm_name(name):
    t = re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\([^)]*\)", " ", str(name or "").lower()))
    return " ".join(w for w in re.split(r"\s+", t) if len(w) > 1 and w not in STOP)


def listing_rank(symbol):
    m = re.search(r"\.([A-Z]+)$", symbol)
    if not m:
        return 0
    return SUFFIX_RANK.get(m.group(1), 5)


def pretty_exchange(e):
    if not e:
        return None
    if re.match(r"^nasdaq", e, re.I):
        return "NASDAQ"
    if re.match(r"^nyse", e, re.I) and not re.search(r"arca|american", e, re.I):
        return "NYSE"
    return e


async def search(provider, query, types=("equity", "etf")):
    wanted = {ALLOWED[t] for t in types if t in ALLOWED}
    quotes = (await provider.search_listings(query, quotes_count=25))["quotes"]
    rows = []
    for q in quotes:
        if q and q.get("symbol") and q.get("quoteType") in wanted:
            name = re.sub(r"\s+", " ", q.get("shortname") or q.get("longname") or "").strip() or None
            if name:
                rows.append({"symbol": q["symbol"].upper(), "name": name, "quoteType": q["quoteType"], "exchange": q.get("exchDisp") or q.get("exchange") or None,
                             "sector": q.get("sector") or None, "industry": q.get("industry") or None})
    try:
        qs = await provider.quotes([r["symbol"] for r in rows[:20]])
        by = {x["symbol"].upper(): x for x in qs}
        new = []
        for r in rows:
            x = by.get(r["symbol"])
            if x:
                new.append({**r, "currency": x.get("currency"), "exchange": pretty_exchange(x.get("exchange")) or pretty_exchange(r["exchange"]), "price": x.get("price"), "changePercent": x.get("changePercent")})
            else:
                new.append({**r, "exchange": pretty_exchange(r["exchange"]), "currency": None, "price": None, "changePercent": None})
        rows = new
    except Exception:
        rows = [{**r, "exchange": pretty_exchange(r["exchange"]), "currency": None, "price": None, "changePercent": None} for r in rows]

    groups: dict = {}
    for r in rows:
        indian = re.search(r"\.(NS|BO)$", r["symbol"])
        key = f"{r['quoteType']}|IN|{re.sub(r'\.(NS|BO)$', '', r['symbol'])}" if indian else f"{r['quoteType']}|{norm_name(r['name'])}"
        groups.setdefault(key, []).append(r)
    exact = query.strip().upper()
    results = []
    for lst in groups.values():
        srt = sorted(lst, key=lambda r: (-1 if r["symbol"] == exact else listing_rank(r["symbol"])))
        # JS comparator puts an exact symbol match first, otherwise ranks by listing; Python key gives the same ordering with stable ties
        primary, others = srt[0], srt[1:]
        results.append({**primary, "alsoListedOn": [{"symbol": o["symbol"], "exchange": o["exchange"]} for o in others]})
    order = {r["symbol"]: i for i, r in enumerate(rows)}
    results.sort(key=lambda r: (-1, 0) if r["symbol"] == exact else (0, order[r["symbol"]]))
    syms = [r["symbol"] for r in results]
    return {"results": results, "hints": [h["text"] for h in HINTS if h["when"](syms)]}
