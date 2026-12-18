"""Single choke point for every Yahoo call: request budget, per-call timeout, retry with exponential backoff + jitter,
cookie/crumb session reset, circuit breaker and structured timing logs. NOT_FOUND is never retried.

Transport: yfinance's own session layer (`yfinance.data.YfData`: curl_cffi browser impersonation, cookie + crumb handling) is used to call
the same public Yahoo endpoints that yahoo-finance2 calls, so every response has the shape the mappers expect (the shape the yahoo-finance2 JS library used to deliver).
Blocking calls run in worker threads (asyncio.to_thread) so the event loop never stalls."""
from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime, UTC

from ... import logger as log
from ...errors import ProviderError, classify
from ...limiter import Limiter

Q1 = "https://query1.finance.yahoo.com"
Q2 = "https://query2.finance.yahoo.com"
DATE_KEYS = {"regularMarketTime", "exDividendDate", "dividendDate", "startDate", "quarter", "earningsDate", "lastFiscalYearEnd", "nextFiscalYearEnd",
             "mostRecentQuarter", "lastSplitDate", "fundInceptionDate", "postMarketTime", "preMarketTime", "firstTradeDateMilliseconds", "firstTradeDateEpochUtc"}


def flatten(obj, key=None):
    """Normalise Yahoo JSON (the historical yahoo-finance2 conventions): {raw, fmt} -> raw, {} -> None, known epoch-second date fields -> datetime (UTC)."""
    if isinstance(obj, dict):
        if "raw" in obj and len(obj) <= 4:
            return flatten(obj["raw"], key)
        if not obj:
            return None
        return {k: flatten(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [flatten(v, key) for v in obj]
    if key in DATE_KEYS and isinstance(obj, (int, float)) and not isinstance(obj, bool) and obj:
        try:
            return datetime.fromtimestamp(obj / 1000 if obj >= 1e12 else obj, UTC)
        except (OverflowError, OSError, ValueError):
            return obj
    return obj


def camel(k: str) -> str:
    """Statement key style: 'TotalRevenue' -> 'totalRevenue', 'EBITDA' stays, 'NormalizedEBITDA' -> 'normalizedEBITDA'."""
    return k if len(k) > 1 and k[0].isupper() and k[1].isupper() else k[:1].lower() + k[1:]


class YfApi:
    """The `yf` facade the provider calls: sync methods returning normalised Yahoo data. Runs inside worker threads."""

    def __init__(self, data=None):
        self._data = data

    @property
    def data(self):
        if self._data is None:
            from yfinance.data import YfData
            self._data = YfData()
        return self._data

    def reset(self):
        """Forget cookie + crumb so the next call negotiates a fresh session."""
        try:
            d = self.data
            for attr in ("_cookie", "_crumb"):
                if hasattr(d, attr):
                    setattr(d, attr, None)
        except Exception:
            pass

    def _get(self, url, params=None, timeout=15):
        r = self.data.get(url, params=params, timeout=timeout)
        status = getattr(r, "status_code", 200)
        try:
            body = r.json()
        except Exception:
            body = None
        if status == 404:
            desc = _find_error(body) or "Not Found"
            raise ProviderError("NOT_FOUND", desc)
        if status == 429:
            raise ProviderError("RATE_LIMITED", "Too Many Requests")
        if status in (401, 403):
            raise ProviderError("AUTH_SESSION", f"Unauthorized ({status}): invalid crumb or cookie")
        if status >= 500:
            raise ProviderError("UPSTREAM", f"Yahoo HTTP {status}")
        if status >= 400:
            desc = _find_error(body)
            raise ProviderError("NOT_FOUND" if desc and "not found" in desc.lower() else "UPSTREAM", desc or f"Yahoo HTTP {status}")
        if body is None:
            raise ProviderError("UPSTREAM", "Yahoo returned a non-JSON response")
        return body

    # ---- endpoints ---------------------------------------------------------------------------------------------------------------
    def quote(self, symbols, timeout=15):
        syms = [symbols] if isinstance(symbols, str) else list(symbols)
        body = self._get(f"{Q1}/v7/finance/quote", {"symbols": ",".join(syms), "lang": "en-US", "region": "US"}, timeout)
        rows = ((body.get("quoteResponse") or {}).get("result")) or []
        return [flatten(r) for r in rows]

    def quote_summary(self, symbol, modules, timeout=15):
        body = self._get(f"{Q2}/v10/finance/quoteSummary/{symbol}", {"modules": ",".join(modules), "formatted": "false", "lang": "en-US", "region": "US", "corsDomain": "finance.yahoo.com"}, timeout)
        qs = body.get("quoteSummary") or {}
        if qs.get("error"):
            desc = (qs["error"] or {}).get("description") or "error"
            raise ProviderError("NOT_FOUND" if "not found" in desc.lower() or (qs["error"] or {}).get("code") == "Not Found" else "UPSTREAM", desc)
        res = (qs.get("result") or [None])[0]
        if res is None:
            raise ProviderError("NOT_FOUND", f"Quote not found for ticker symbol: {symbol}")
        return flatten(res)

    def search(self, query, quotes_count=6, news_count=4, timeout=15):
        body = self._get(f"{Q2}/v1/finance/search", {"q": query, "quotesCount": quotes_count, "newsCount": news_count, "enableFuzzyQuery": "false",
                                                    "quotesQueryId": "tss_match_phrase_query", "multiQuoteQueryId": "multi_quote_single_token_query", "newsQueryId": "news_cie_vespa",
                                                    "enableCb": "true", "enableNavLinks": "true", "enableEnhancedTrivialQuery": "true", "lang": "en-US", "region": "US"}, timeout)
        return {"quotes": [flatten(q) for q in body.get("quotes") or []], "news": body.get("news") or []}

    def screener(self, scr_id, count=10, timeout=15):
        body = self._get(f"{Q1}/v1/finance/screener/predefined/saved", {"scrIds": scr_id, "count": count, "formatted": "false", "lang": "en-US", "region": "US", "corsDomain": "finance.yahoo.com"}, timeout)
        res = ((body.get("finance") or {}).get("result") or [None])[0] or {}
        return {"quotes": [flatten(q) for q in res.get("quotes") or []]}

    def recommendations(self, symbol, timeout=15):
        body = self._get(f"{Q2}/v6/finance/recommendationsbysymbol/{symbol}", {}, timeout)
        return ((body.get("finance") or {}).get("result") or [])

    def chart(self, symbol, period1, period2, interval, include_pre_post=None, timeout=20):
        params = {"period1": int(period1.timestamp()), "period2": int(period2.timestamp()), "interval": interval, "events": "div|split|earn", "lang": "en-US", "region": "US"}
        if include_pre_post is not None:
            params["includePrePost"] = "true" if include_pre_post else "false"
        body = self._get(f"{Q2}/v8/finance/chart/{symbol}", params, timeout)
        ch = body.get("chart") or {}
        if ch.get("error"):
            desc = (ch["error"] or {}).get("description") or "error"
            raise ProviderError("NOT_FOUND" if "not found" in desc.lower() or "delisted" in desc.lower() else "UPSTREAM", desc)
        res = (ch.get("result") or [None])[0]
        if not res:
            raise ProviderError("NOT_FOUND", f"No data found, symbol may be delisted: {symbol}")
        ts = res.get("timestamp") or []
        ind = res.get("indicators") or {}
        q = (ind.get("quote") or [{}])[0] or {}
        adj = ((ind.get("adjclose") or [{}])[0] or {}).get("adjclose") or []
        quotes = []
        for i, t in enumerate(ts):
            def at(key, i=i):
                arr = q.get(key) or []
                return arr[i] if i < len(arr) else None
            quotes.append({"date": datetime.fromtimestamp(t, UTC), "open": at("open"), "high": at("high"), "low": at("low"), "close": at("close"), "volume": at("volume"),
                           "adjclose": adj[i] if i < len(adj) else None})
        return {"meta": res.get("meta") or {}, "quotes": quotes}

    def fundamentals_time_series(self, symbol, period1, period2, type_, module, timeout=20):
        from yfinance.const import fundamentals_keys
        keys = fundamentals_keys[module]
        types = ",".join(f"{type_}{k}" for k in keys)
        body = self._get(f"{Q1}/ws/fundamentals-timeseries/v1/finance/timeseries/{symbol}", {"symbol": symbol, "type": types, "period1": int(period1.timestamp()),
                                                                                             "period2": int(period2.timestamp()), "merge": "false", "padTimeSeries": "true", "lang": "en-US", "region": "US"}, timeout)
        series = (body.get("timeseries") or {}).get("result") or []
        rows: dict = {}
        for s_ in series:
            tname = ((s_.get("meta") or {}).get("type") or [None])[0]
            if not tname or tname not in s_:
                continue
            key = camel(tname[len(type_):])
            for pt in s_[tname] or []:
                if not pt:
                    continue
                d = pt.get("asOfDate")
                row = rows.setdefault(d, {"date": datetime.fromisoformat(d).replace(tzinfo=UTC), "periodType": pt.get("periodType")})
                rv = pt.get("reportedValue")
                row[key] = rv.get("raw") if isinstance(rv, dict) else rv
        return [rows[d] for d in sorted(rows)]


def _find_error(body):
    try:
        for v in (body or {}).values():
            if isinstance(v, dict) and v.get("error"):
                e = v["error"]
                return e.get("description") if isinstance(e, dict) else str(e)
    except Exception:
        pass
    return None


class YahooClient:
    def __init__(self, yf=None, limiter=None, timeout_ms=15000, retries=3, base_delay_ms=400, sleep=None, random=None, now=None, breaker=None, rps=8):
        self._yf = yf
        self._injected = yf is not None
        self.limiter = limiter or Limiter(rate_per_sec=rps, burst=max(4, rps * 2))
        self.timeout_ms, self.retries, self.base_delay_ms = timeout_ms, retries, base_delay_ms
        self.sleep = sleep or (lambda ms: asyncio.sleep(ms / 1000))
        import random as _r
        self.random = random or _r.random
        self.now = now or (lambda: time.time() * 1000)
        self.breaker = {"threshold": 5, "openMs": 30000, **(breaker or {}), "failures": 0, "openUntil": 0}
        self.stats = {"calls": 0, "errors": 0, "retries": 0, "notFound": 0, "blocked": 0, "byLabel": {}}
        self.last_blocked_log = float("-inf")

    @property
    def yf(self):
        if self._yf is None:
            self._yf = YfApi()
        return self._yf

    def reset_session(self):
        if not self._injected and self._yf is not None:
            self._yf.reset()

    async def call(self, label, fn, timeout_ms=None, retries=None):
        """fn(yf) is a SYNC callable executed in a worker thread."""
        timeout_ms = timeout_ms or self.timeout_ms
        retries = self.retries if retries is None else retries
        if self.now() < self.breaker["openUntil"]:
            raise ProviderError("CIRCUIT_OPEN", "Market data provider temporarily unavailable (circuit open)")
        s = self.stats["byLabel"].setdefault(label, {"n": 0, "ok": 0, "totalMs": 0})
        attempt = 0
        while True:
            attempt += 1
            t0 = self.now()
            self.stats["calls"] += 1
            try:
                async def run():
                    return await asyncio.wait_for(asyncio.to_thread(fn, self.yf), timeout=timeout_ms / 1000)
                try:
                    result = await self.limiter.schedule(run)
                except TimeoutError:
                    raise ProviderError("TIMEOUT", f"Yahoo {label} timed out after {timeout_ms} ms") from None
                ms = round(self.now() - t0)
                s["n"] += 1
                s["ok"] += 1
                s["totalMs"] += ms
                self.breaker["failures"] = 0
                log.info("yahoo.call", label=label, ms=ms, attempt=attempt, ok=True)
                return result
            except asyncio.CancelledError:
                raise
            except Exception as err:
                ms = round(self.now() - t0)
                code = classify(err)
                s["n"] += 1
                s["totalMs"] += ms
                if code in ("NOT_FOUND", "BAD_REQUEST"):
                    self.stats["notFound"] += 1
                    log.info("yahoo.call", label=label, ms=ms, attempt=attempt, ok=False, code=code)
                    raise err if isinstance(err, ProviderError) else ProviderError(code, str(err)) from None
                self.stats["errors"] += 1
                self.breaker["failures"] += 1
                retriable = code in ("UPSTREAM", "RATE_LIMITED", "AUTH_SESSION", "TIMEOUT")
                log.warn("yahoo.call", label=label, ms=ms, attempt=attempt, ok=False, code=code, error=str(err)[:160])
                if self.breaker["failures"] >= self.breaker["threshold"]:
                    self.breaker["openUntil"] = self.now() + self.breaker["openMs"]
                    log.error("yahoo.circuit_open", openMs=self.breaker["openMs"])
                if not retriable or attempt > retries:
                    if code in ("RATE_LIMITED", "AUTH_SESSION"):
                        self._note_blocked(label, code)
                    raise err if isinstance(err, ProviderError) and not (isinstance(err, ProviderError) and err.code == "AUTH_SESSION") else ProviderError(
                        "RATE_LIMITED" if code == "AUTH_SESSION" else code, f"Yahoo {label} failed: {str(err)[:120]}") from None
                if code == "AUTH_SESSION":
                    self.reset_session()
                self.stats["retries"] += 1
                await self.sleep(self.base_delay_ms * 2 ** (attempt - 1) * (0.5 + self.random()))

    def _note_blocked(self, label, code):
        """One clear log line (at most once a minute) when Yahoo is refusing this server (HTTP 429 or crumb/cookie failures: typical for shared cloud IPs)."""
        self.stats["blocked"] += 1
        if self.now() - self.last_blocked_log < 60_000:
            return
        self.last_blocked_log = self.now()
        log.error("yahoo.blocked", label=label, code=code,
                  hint="Yahoo is rate-limiting or rejecting this server (common on cloud IPs). Lower YAHOO_RPS, raise CACHE_TTL_MULTIPLIER / QUOTE_POLL_MULTIPLIER, or retry later.")


_ = json
