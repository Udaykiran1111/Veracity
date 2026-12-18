"""Cache TTLs in seconds, identical to backend/src/cache/ttl.js. CACHE_TTL_MULTIPLIER lengthens all but quoteSnapshot."""
BASE = {
    "quoteSnapshot": 5, "intraday": 60, "daily": 900, "indices": 60, "movers": 60, "news": 600, "search": 300,
    "profile": 86400, "statements": 86400, "ownership": 86400, "peers": 86400, "stats": 60, "about": 86400,
    "companyNews": 600, "researchNarrative": 21600, "researchResult": 900, "universe": 604800,
}


def make_ttl(multiplier: float = 1) -> dict:
    return {k: (v if k == "quoteSnapshot" else v * multiplier) for k, v in BASE.items()}
