"""Yahoo Finance provider: the ONLY market/financial data source. Every upstream call goes through client.YahooClient.
Final-shape builders (stats, statements, about, fundamentals) are pure; the YahooProvider class adds the I/O. Port of providers/yahoo/index.js + stocks.js."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, UTC

from ...errors import ProviderError
from ...freshness import describe
from ...util import iso_now
from ..envelope import finite, metric, ok, partial, unavailable
from . import mappers as M
from .chart import normalize_chart, plan_range
from .client import YahooClient

DAY_MS = 864e5
FIELDS = {
    "income": ["revenue", "costOfRevenue", "grossProfit", "researchAndDevelopmentExpenses", "sellingGeneralAndAdministrativeExpenses", "operatingIncome", "ebitda", "interestExpense", "netIncome", "eps"],
    "balance": ["cashAndCashEquivalents", "cashAndShortTermInvestments", "netReceivables", "inventory", "totalCurrentAssets", "totalAssets", "accountPayables", "shortTermDebt", "longTermDebt", "totalDebt", "totalLiabilities", "totalEquity"],
    "cashflow": ["operatingCashFlow", "capitalExpenditure", "freeCashFlow", "dividendsPaid", "commonStockRepurchased", "repaymentOfDebt"],
}


def _ms(iso):
    t = M._to_datetime(iso)
    return None if t is None else t.timestamp() * 1000


def same_day(a, b, tol_days=5):
    ma, mb = _ms(a), _ms(b)
    return bool(a and b and ma is not None and mb is not None and abs(ma - mb) <= tol_days * DAY_MS)


def pct(v):
    return None if finite(v) is None else v * 100


# ------------------------------------------------------------------ STATS
def build_stats(quote=None, summary=None, key_stats=None, financial=None, price=None, fetched_at=None):
    quote, summary, key_stats, financial, price = quote or {}, summary or {}, key_stats or {}, financial or {}, price or {}
    fetched_at = fetched_at or iso_now()
    q = M.map_market_quote(quote)
    currency = q["currency"] or M.s(price.get("currency"))
    fin = M.s(financial.get("financialCurrency"))
    as_of = q["quoteTime"]

    def m(v, unit, **extra):
        return metric(v, unit=unit, source="yahoo.quote", asOf=as_of, currency=currency if unit == "currency" else None, **extra)

    def sd(v, unit, **extra):
        return metric(v, unit=unit, source="yahoo.summaryDetail", asOf=fetched_at, currency=currency if unit == "currency" else None, **extra)
    ex_div = {**metric(None, unit="date", source="yahoo.summaryDetail", asOf=fetched_at), "value": None, "date": M.iso_date(summary.get("exDividendDate"))}
    return {
        "symbol": q["symbol"], "name": q["name"], "currency": currency, "financialCurrency": fin, "exchange": q["exchange"], "quoteType": q["quoteType"],
        "marketState": q["marketState"], "quoteTime": q["quoteTime"], "timezone": q["timezone"], "timezoneShort": q["timezoneShort"],
        "freshness": describe(q),
        "metrics": {
            "price": m(q["price"], "currency"), "change": m(q["change"], "currency"), "changePercent": m(q["changePercent"], "percent"),
            "previousClose": m(q["previousClose"], "currency"), "open": m(q["open"], "currency"), "dayHigh": m(q["dayHigh"], "currency"), "dayLow": m(q["dayLow"], "currency"),
            "volume": m(q["volume"], "shares"), "averageVolume": m(q["averageVolume"], "shares", note="3-month average"), "marketCap": m(q["marketCap"], "currency"),
            "yearHigh": m(q["yearHigh"], "currency"), "yearLow": m(q["yearLow"], "currency"),
            "peTTM": m(q["pe"], "ratio", note="trailing twelve months"),
            "forwardPE": sd(M.first(summary.get("forwardPE"), key_stats.get("forwardPE")), "ratio"),
            "epsTTM": m(q["eps"], "currency", note="trailing twelve months"),
            "dividendYield": sd(pct(summary.get("dividendYield")), "percent"), "dividendRate": sd(summary.get("dividendRate"), "currency"),
            "exDividendDate": ex_div,
            "beta": sd(M.first(summary.get("beta"), key_stats.get("beta")), "number"),
            "sharesOutstanding": metric(key_stats.get("sharesOutstanding"), unit="shares", source="yahoo.defaultKeyStatistics", asOf=fetched_at),
            "priceToBook": metric(M.first(key_stats.get("priceToBook"), summary.get("priceToBook")), unit="ratio", source="yahoo.defaultKeyStatistics", asOf=fetched_at),
            "ebitdaTTM": metric(financial.get("ebitda"), unit="currency", source="yahoo.financialData", asOf=fetched_at, currency=fin, note="trailing twelve months; banks have none"),
            "revenueTTM": metric(financial.get("totalRevenue"), unit="currency", source="yahoo.financialData", asOf=fetched_at, currency=fin, note="trailing twelve months"),
        },
    }


# ------------------------------------------------------------------ STATEMENTS
def build_statements(kind, period, rows=None, earnings_history=None, financial_currency=None, price_currency=None):
    rows = rows or {}
    limit = 8 if period == "quarterly" else 5

    def sorted_(arr, mapper):
        return sorted([r for r in (mapper(x) for x in (arr or [])) if r["date"]], key=lambda r: r["date"], reverse=True)
    income, balance, cash = sorted_(rows.get("financials"), M.map_income), sorted_(rows.get("balance"), M.map_balance), sorted_(rows.get("cashflow"), M.map_cash_flow)
    base = income if kind == "income" else balance if kind == "balance" else cash
    same_cur = bool(financial_currency) and bool(price_currency) and financial_currency == price_currency
    out = []
    for r in base[:limit]:
        values, meta = {}, {}
        for f in FIELDS[kind]:
            values[f] = None if f in ("ebitda", "eps") else M.num(r.get(f))
        if kind == "income":
            if finite(r.get("ebitdaReported")) is not None:
                values["ebitda"] = r["ebitdaReported"]
                meta["ebitda"] = {"source": "yahoo.EBITDA"}
            elif finite(r.get("normalizedEbitda")) is not None:
                values["ebitda"] = r["normalizedEbitda"]
                meta["ebitda"] = {"source": "yahoo.normalizedEBITDA", "note": "normalized: adjusted for unusual items"}
            else:
                cf = next((c for c in cash if same_day(c["date"], r["date"], 3)), None)
                da = M.first(r.get("depreciationAndAmortization"), (cf or {}).get("depreciationAndAmortization"))
                if finite(r.get("operatingIncome")) is not None and da is not None:
                    values["ebitda"] = r["operatingIncome"] + da
                    meta["ebitda"] = {"source": "derived", "derived": True, "formula": "operatingIncome + depreciationAndAmortization",
                                      "inputs": {"operatingIncome": r["operatingIncome"], "depreciationAndAmortization": da}}
                else:
                    meta["ebitda"] = {"unavailable": "Yahoo provides no EBITDA and the inputs for deriving it are missing"}
            if period == "quarterly":
                hit = next((e for e in (earnings_history or []) if same_day(e.get("quarter"), r["date"], 6) and finite(e.get("epsActual")) is not None), None)
                if hit:
                    values["eps"] = hit["epsActual"]
                    meta["eps"] = {"source": "yahoo.earningsHistory", "reported": True, "currency": price_currency}
                else:
                    meta["eps"] = {"unavailable": "Reported EPS exists only for the last 4 quarters"}
            else:
                b = next((x for x in balance if same_day(x["date"], r["date"], 5)), None)
                ni = M.first(r.get("netIncomeCommon"), r.get("netIncome"))
                shares = (b or {}).get("ordinarySharesNumber")
                disc = r.get("netIncomeDiscontinued")
                if disc:
                    meta["eps"] = {"unavailable": "Discontinued operations in this year: EPS cannot be derived reliably"}
                elif not same_cur:
                    meta["eps"] = {"unavailable": f"Statement currency ({financial_currency or '?'}) differs from share-price currency ({price_currency or '?'})"}
                elif finite(ni) is None or not shares:
                    meta["eps"] = {"unavailable": "Net income or share count missing"}
                else:
                    values["eps"] = ni / shares
                    meta["eps"] = {"source": "derived", "derived": True, "approximate": True, "currency": price_currency,
                                   "formula": "netIncomeCommonStockholders / ordinarySharesNumber (period end)", "inputs": {"netIncomeCommonStockholders": ni, "ordinarySharesNumber": shares},
                                   "note": "approximation: period-end shares, not weighted average"}
        disc = r.get("netIncomeDiscontinued")
        flags = {"discontinuedOperations": finite(disc) is not None and disc != 0} if kind == "income" else {}
        out.append({"periodEnd": r["date"], "fiscalYear": r["fiscalYear"], "values": values, "meta": meta, "flags": flags})
    return {"kind": kind, "period": period, "currency": financial_currency, "priceCurrency": price_currency, "rows": out, "fields": FIELDS[kind]}


# ------------------------------------------------------------------ FUNDAMENTALS / ABOUT
def build_fundamentals(raw=None):
    raw = raw or {}
    return {"keyStats": M.map_key_statistics(raw), "ownership": M.map_ownership(raw), "dividend": M.map_dividend(raw),
            "financialCurrency": M.s((raw.get("financialData") or {}).get("financialCurrency")), "priceCurrency": M.s((raw.get("price") or {}).get("currency"))}


def build_about(asset=None, price=None):
    import re
    asset, price = asset or {}, price or {}
    officers = [{"name": M.s(o.get("name")), "title": M.s(o.get("title")), "age": M.num(o.get("age"))} for o in asset.get("companyOfficers") or []]
    officers = [o for o in officers if o["name"]]
    ceo = next((o for o in asset.get("companyOfficers") or [] if re.search(r"chief executive officer|\bceo\b", o.get("title") or "", re.I)), None)
    addr = ", ".join(str(x) for x in [asset.get("address1"), asset.get("city"), asset.get("state"), asset.get("zip"), asset.get("country")] if x)
    return {
        "symbol": M.s(price.get("symbol")), "name": M.s(price.get("longName")) or M.s(price.get("shortName")), "description": M.s(asset.get("longBusinessSummary")),
        "sector": M.s(asset.get("sector")), "industry": M.s(asset.get("industry")), "website": M.s(asset.get("website")), "country": M.s(asset.get("country")),
        "city": M.s(asset.get("city")), "state": M.s(asset.get("state")), "address": addr or None, "phone": M.s(asset.get("phone")),
        "employees": M.num(asset.get("fullTimeEmployees")), "ceo": M.s(ceo.get("name")) if ceo else None, "officers": officers[:8],
        "exchange": M.s(price.get("exchangeName")), "currency": M.s(price.get("currency")), "quoteType": M.s(price.get("quoteType")), "marketCap": M.num(price.get("marketCap")),
    }


# ------------------------------------------------------------------ I/O
class YahooProvider:
    def __init__(self, client: YahooClient | None = None):
        self.y = client or YahooClient()

    # raw helpers
    async def get_quote_summary(self, symbol, modules):
        return await self.y.call("quoteSummary", lambda yf: yf.quote_summary(symbol.upper(), modules))

    async def quotes(self, symbols):
        lst = list(dict.fromkeys(str(s).upper() for s in symbols))
        if not lst:
            return []
        rows = await self.y.call("quote", lambda yf: yf.quote(lst))
        return [q for q in (M.map_market_quote(r) for r in rows or []) if q["symbol"]]

    async def search_listings(self, query, quotes_count=15, news_count=0):
        res = await self.y.call("search", lambda yf: yf.search(query, quotes_count, news_count))
        return {"quotes": res.get("quotes") or [], "news": [M.map_news_item(n) for n in res.get("news") or []]}

    async def news(self, query, count=20):
        res = await self.y.call("search", lambda yf: yf.search(query, 0, count))
        return [n for n in (M.map_news_item(x) for x in res.get("news") or []) if n["title"] and n["url"]]

    async def screener(self, kind, count=10):
        sid = {"gainers": "day_gainers", "losers": "day_losers", "active": "most_actives"}.get(kind)
        if not sid:
            raise ProviderError("BAD_REQUEST", f'Unknown screener "{kind}"')
        res = await self.y.call("screener", lambda yf: yf.screener(sid, count))
        return [q for q in (M.map_market_quote(r) for r in res.get("quotes") or []) if q["symbol"] and q["price"] is not None]

    async def recommendations(self, symbol):
        rec = await self.y.call("recommendationsBySymbol", lambda yf: yf.recommendations(symbol.upper()))
        first = rec[0] if isinstance(rec, list) and rec else rec if isinstance(rec, dict) else None
        return [r["symbol"] for r in (first or {}).get("recommendedSymbols") or [] if r.get("symbol")]

    async def get_chart_ohlcv(self, symbol, range_key):
        plan = plan_range(range_key)
        if not plan:
            e = ProviderError("BAD_REQUEST", f'Unsupported range "{range_key}"')
            e.code = "BAD_REQUEST"
            raise e
        sym = symbol.upper()
        intraday = plan["sessions"] is not None
        res, quote = await asyncio.gather(
            self.y.call("chart", lambda yf: yf.chart(sym, plan["period1"], plan["period2"], plan["interval"], False if intraday else None)),
            self.get_quote_summary(sym, ["price"]) if plan["key"] == "1D" else _none())
        out = normalize_chart(res["quotes"], res["meta"], plan)
        if not out["points"]:
            raise ProviderError("NOT_FOUND", f"No chart data for {sym} ({plan['key']})")
        if isinstance(quote, dict):
            out["previousClose"] = M.num((quote.get("price") or {}).get("regularMarketPreviousClose"))
        return {"symbol": sym, "range": plan["key"], **out, "source": "Yahoo Finance", "fetchedAt": iso_now(), "asOf": out["points"][-1]["t"]}

    async def _fts(self, sym, type_, module):
        p1 = datetime.now(UTC) - timedelta(days=5.5 * 365)
        return await self.y.call("fundamentalsTimeSeries", lambda yf: yf.fundamentals_time_series(sym, p1, datetime.now(UTC), type_, module))

    async def get_stats(self, symbol):
        sym = symbol.upper()
        quote_task = self.y.call("quote", lambda yf: yf.quote(sym))
        sum_task = self.y.call("quoteSummary", lambda yf: yf.quote_summary(sym, ["price", "summaryDetail", "defaultKeyStatistics", "financialData"]))
        quote, sm = await asyncio.gather(quote_task, sum_task, return_exceptions=True)
        if isinstance(quote, BaseException):
            raise quote
        rows = quote or []
        qrow = rows[0] if rows else None
        if not qrow or not qrow.get("symbol"):
            raise ProviderError("NOT_FOUND", f"Quote not found for symbol: {sym}")
        missing = []
        if isinstance(sm, BaseException):
            if isinstance(sm, asyncio.CancelledError):
                raise sm
            missing.append("summaryDetail/defaultKeyStatistics/financialData")
            sm = {}
        data = build_stats(qrow, sm.get("summaryDetail"), sm.get("defaultKeyStatistics"), sm.get("financialData"), sm.get("price"), iso_now())
        return partial(data, missing, asOf=data["quoteTime"]) if missing else ok(data, asOf=data["quoteTime"])

    async def get_statements(self, symbol, kind="income", period="annual"):
        if kind not in FIELDS:
            return unavailable(f'Unknown statement "{kind}"')
        if period not in ("annual", "quarterly"):
            return unavailable(f'Unknown period "{period}"')
        sym = symbol.upper()
        needs = {"income": ["financials", "balance-sheet", "cash-flow"], "balance": ["balance-sheet"], "cashflow": ["cash-flow"]}[kind]
        missing: list = []

        async def fts(mod):
            try:
                return await self._fts(sym, period, mod)
            except Exception as e:
                if kind != "income" or mod == "financials" or isinstance(e, asyncio.CancelledError):
                    raise
                missing.append(mod)
                return []

        async def summ():
            try:
                return await self.y.call("quoteSummary", lambda yf: yf.quote_summary(sym, ["financialData", "price", "earningsHistory"]))
            except ProviderError as e:
                if e.code == "NOT_FOUND":
                    raise
                missing.append("financialData/earningsHistory")
                return {}
            except Exception:
                missing.append("financialData/earningsHistory")
                return {}
        settled = await asyncio.gather(*[fts(m) for m in needs], summ())
        sm = settled[-1]
        by_mod = dict(zip(needs, settled[:-1], strict=True))
        rows = {"financials": by_mod.get("financials"), "balance": by_mod.get("balance-sheet"), "cashflow": by_mod.get("cash-flow")}
        if not (rows["financials"] or rows["balance"] or rows["cashflow"] or []):
            what = "cash-flow" if kind == "cashflow" else "balance-sheet" if kind == "balance" else "income"
            hint = " (quarterly cash flow is often missing for Indian companies — try Annual)" if period == "quarterly" else ""
            return unavailable(f"Yahoo has no {period} {what} statements for {sym}{hint}")
        data = build_statements(kind, period, rows, (sm.get("earningsHistory") or {}).get("history") or [], M.s((sm.get("financialData") or {}).get("financialCurrency")), M.s((sm.get("price") or {}).get("currency")))
        as_of = data["rows"][0]["periodEnd"] if data["rows"] else None
        return partial(data, missing, asOf=as_of) if missing else ok(data, asOf=as_of)

    async def get_fundamentals(self, symbol):
        sym = symbol.upper()
        raw = await self.y.call("quoteSummary", lambda yf: yf.quote_summary(sym, ["financialData", "defaultKeyStatistics", "summaryDetail", "majorHoldersBreakdown", "price"]))
        if not raw or not raw.get("price"):
            return unavailable("Symbol not found")
        return ok(build_fundamentals(raw), asOf=None)

    async def get_about(self, symbol):
        sym = symbol.upper()
        sm = await self.y.call("quoteSummary", lambda yf: yf.quote_summary(sym, ["assetProfile", "price", "summaryDetail"]))
        if not sm.get("price"):
            return unavailable("Symbol not found")
        data = build_about(sm.get("assetProfile") or {}, sm["price"])
        return partial(data, ["assetProfile"]) if not sm.get("assetProfile") else ok(data)

    def telemetry(self):
        return {**self.y.stats, "limiter": self.y.limiter.stats, "circuitOpen": self.y.now() < self.y.breaker["openUntil"]}


async def _none():
    return None
