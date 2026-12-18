"""Universe of known large companies (Nifty 50 + Next 50 + S&P 500) with sector/industry/market cap from Yahoo (assetProfile + batched quotes).
Built lazily, cached 7 days (memory + disk), bounded request rate (every call goes through the Yahoo client limiter). Used for industry peers and India movers."""
import asyncio
import hashlib
import json
import math
import re
import time
from pathlib import Path

from .. import logger as log
from ..config_universe import load_universe_lists
from ..util import iso_ms

DEFAULT_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "universe-cache.json"
TTL_MS = 7 * 24 * 3600 * 1000


def base(s): return re.sub(r"\.[A-Z]+$", "", str(s).upper())
def region_of(s): return "india" if re.search(r"\.(NS|BO)$", s, re.I) else "other" if re.search(r"\.[A-Z]{1,3}$", s, re.I) else "us"


class UniverseService:
    def __init__(self, provider, now=None, file=DEFAULT_FILE, lists=None, universe_dir=None, ttl_ms=TTL_MS, chunk=20):
        self.provider, self.file, self.ttl_ms, self.chunk = provider, Path(file) if file else None, ttl_ms, chunk
        self.now = now or (lambda: time.time() * 1000)
        self.lists = lists if lists is not None else load_universe_lists(universe_dir)
        self.map = None
        self.built_at = None
        self.building = None
        self.progress = {"done": 0, "total": 0}
        self.failed = []

    def all_symbols(self): return list(dict.fromkeys(s for lst in self.lists for s in lst["symbols"]))
    def fingerprint(self): return hashlib.sha1(",".join(sorted(self.all_symbols())).encode()).hexdigest()[:16]
    def list_for(self, symbol): return next((lst for lst in self.lists if symbol.upper() in lst["symbols"]), None)

    def _read_disk(self):
        try:
            j = json.loads(self.file.read_text("utf-8"))
            if j and j.get("builtAt") and isinstance(j.get("entries"), list) and j.get("fingerprint") == self.fingerprint():
                return j
        except Exception:
            pass
        return None

    def _write_disk(self):
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            self.file.write_text(json.dumps({"fingerprint": self.fingerprint(), "builtAt": self.built_at, "failed": self.failed, "entries": list(self.map.values())}), "utf-8")
        except Exception as e:
            log.warn("universe.disk_write_failed", error=str(e))

    def fresh(self): return bool(self.map and self.built_at and self.now() - self.built_at < self.ttl_ms)

    def status(self):
        return {"size": len(self.map) if self.map else 0, "builtAt": iso_ms(self.built_at) if self.built_at else None,
                "expiresAt": iso_ms(self.built_at + self.ttl_ms) if self.built_at else None, "building": bool(self.building), "progress": self.progress, "failed": len(self.failed),
                "lists": [{"name": l["name"], "source": l.get("source") or "fallback", "count": len(l["symbols"]), "lastReviewed": l.get("lastReviewed"), "warnings": l.get("warnings") or []} for l in self.lists]}

    async def ensure(self, force=False):
        if not force and self.fresh():
            return self.map
        if not force and not self.map and self.file:
            d = self._read_disk()
            if d and self.now() - d["builtAt"] < self.ttl_ms:
                self.map = {e["symbol"]: e for e in d["entries"]}
                self.built_at, self.failed = d["builtAt"], d.get("failed") or []
                return self.map
        if not self.building:
            async def run():
                try:
                    await self._build()
                finally:
                    self.building = None
            self.building = asyncio.get_running_loop().create_task(run())
        await asyncio.shield(self.building)
        return self.map

    async def _profile(self, s):
        try:
            return (await self.provider.get_quote_summary(s, ["assetProfile"])).get("assetProfile") or None
        except Exception:
            return None

    async def _quotes(self, part):
        try:
            return await self.provider.quotes(part)
        except Exception:
            return []

    async def _build(self):
        symbols = self.all_symbols()
        self.progress = {"done": 0, "total": len(symbols)}
        out, failed, t0 = {}, [], self.now()
        for i in range(0, len(symbols), self.chunk):
            part = symbols[i:i + self.chunk]
            quotes, *profiles = await asyncio.gather(self._quotes(part), *[self._profile(s) for s in part])
            q_by = {q["symbol"].upper(): q for q in quotes}
            for s, p in zip(part, profiles, strict=True):
                q = q_by.get(s)
                if not q and not p:
                    failed.append(s)
                    continue
                out[s] = {"symbol": s, "name": (q or {}).get("name"), "sector": (p or {}).get("sector"), "industry": (p or {}).get("industry"), "country": (p or {}).get("country"),
                          "marketCap": (q or {}).get("marketCap"), "currency": (q or {}).get("currency"), "exchange": (q or {}).get("exchange"), "region": region_of(s)}
            self.progress["done"] = min(len(symbols), i + len(part))
        self.map, self.built_at, self.failed = out, self.now(), failed
        self._write_disk()
        log.info("universe.built", size=len(out), failed=len(failed), ms=self.now() - t0)

    async def entry_for(self, symbol):
        sym = symbol.upper()
        m = await self.ensure()
        if sym in m:
            return m[sym]
        qs, prof = await asyncio.gather(self._quotes([sym]), self._profile(sym))
        q = qs[0] if qs else None
        if not q and not prof:
            return None
        return {"symbol": sym, "name": (q or {}).get("name"), "sector": (prof or {}).get("sector"), "industry": (prof or {}).get("industry"), "country": (prof or {}).get("country"),
                "marketCap": (q or {}).get("marketCap"), "currency": (q or {}).get("currency"), "exchange": (q or {}).get("exchange"), "region": region_of(sym), "live": True}

    async def peers(self, symbol, max_n=5):
        target = await self.entry_for(symbol)
        if not target:
            return {"status": "unavailable", "reason": "Symbol not found", "peers": []}
        if target["region"] == "other":
            return {"status": "unavailable", "reason": "Peer universe covers US (S&P 500) and India (Nifty 100) only", "peers": []}
        if not target.get("industry") and not target.get("sector"):
            return {"status": "unavailable", "reason": "Provider has no sector/industry for this symbol", "peers": []}
        m = await self.ensure()
        pool = [e for e in m.values() if e["region"] == target["region"] and base(e["symbol"]) != base(target["symbol"])]

        def dist(e):
            return abs(math.log(e["marketCap"] / target["marketCap"])) if target.get("marketCap") and e.get("marketCap") else math.inf

        def pick(arr):
            seen, uniq = set(), []
            for e in arr:
                if base(e["symbol"]) not in seen:
                    seen.add(base(e["symbol"]))
                    uniq.append(e)
            return sorted(uniq, key=dist)[:max_n]
        match_level = "industry"
        peers = pick([e for e in pool if target.get("industry") and e.get("industry") == target["industry"]])
        if len(peers) < min(3, max_n) and target.get("sector"):
            match_level = "industry+sector" if peers else "sector"
            more = pick([e for e in pool if e.get("sector") == target["sector"] and not any(p["symbol"] == e["symbol"] for p in peers)])
            peers = (peers + more)[:max_n]
        lst = self.list_for(target["symbol"]) or next((l for l in self.lists if l["region"] == target["region"]), None)
        res = {"status": "ok" if peers else "unavailable", "target": {"symbol": target["symbol"], "sector": target.get("sector"), "industry": target.get("industry"), "marketCap": target.get("marketCap")},
               "matchLevel": match_level, "basis": "universe", "universeReviewed": (lst or {}).get("lastReviewed"),
               "peers": [{"symbol": e["symbol"], "name": e["name"], "sector": e["sector"], "industry": e["industry"], "marketCap": e["marketCap"], "currency": e["currency"], "exchange": e["exchange"]} for e in peers]}
        if not peers:
            res["reason"] = "No companies found in the same industry/sector"
        return res
