"""Transport + provider I/O tests with a fake yfinance session object (no network)."""
import asyncio
from datetime import datetime, UTC
from types import SimpleNamespace

import pytest

from app.errors import ProviderError
from app.limiter import Limiter
from app.providers.yahoo.client import YahooClient, YfApi
from app.providers.yahoo.provider import YahooProvider


class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._b = status, body

    def json(self):
        if self._b is None:
            raise ValueError("no json")
        return self._b


class FakeData:
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def get(self, url, params=None, timeout=30):
        self.calls.append((url, params))
        for frag, resp in self.routes.items():
            if frag in url:
                return resp(url, params) if callable(resp) else resp
        raise AssertionError("unexpected url " + url)


def api(routes):
    return YfApi(FakeData(routes))


def test_quote_rows_flattened_and_dates_converted():
    a = api({"/v7/finance/quote": Resp(200, {"quoteResponse": {"result": [{"symbol": "AAPL", "regularMarketTime": 1796983746, "regularMarketPrice": 1.5, "x": {"raw": 3, "fmt": "3"}}]}})})
    rows = a.quote(["AAPL"])
    assert rows[0]["x"] == 3 and rows[0]["regularMarketTime"].year == 2026


@pytest.mark.parametrize("status,body,code", [(404, {"quoteSummary": {"error": {"description": "Quote not found for ticker symbol: ZZ"}}}, "NOT_FOUND"), (429, None, "RATE_LIMITED"),
                                              (401, None, "AUTH_SESSION"), (503, None, "UPSTREAM"), (418, {"finance": {"error": {"description": "teapot"}}}, "UPSTREAM")])
def test_http_status_mapping(status, body, code):
    a = api({"/v10/finance/quoteSummary": Resp(status, body)})
    with pytest.raises(ProviderError) as e:
        a.quote_summary("ZZ", ["price"])
    assert e.value.code == code


def test_non_json_is_upstream_and_empty_result_not_found():
    with pytest.raises(ProviderError) as e:
        api({"/v7/": Resp(200, None)}).quote(["A"])
    assert e.value.code == "UPSTREAM"
    with pytest.raises(ProviderError) as e2:
        api({"/v10/": Resp(200, {"quoteSummary": {"result": None, "error": None}})}).quote_summary("ZZ", ["price"])
    assert e2.value.code == "NOT_FOUND"
    with pytest.raises(ProviderError) as e3:
        api({"/v10/": Resp(200, {"quoteSummary": {"result": None, "error": {"code": "Not Found", "description": "Quote not found"}}})}).quote_summary("ZZ", ["price"])
    assert e3.value.code == "NOT_FOUND"


def test_chart_rows_and_error():
    body = {"chart": {"result": [{"meta": {"currency": "USD", "exchangeTimezoneName": "America/New_York"}, "timestamp": [1700000000, 1700086400],
                                  "indicators": {"quote": [{"open": [1, 2], "high": [2, 3], "low": [0.5, 1], "close": [1.5, None], "volume": [10, 20]}], "adjclose": [{"adjclose": [1.4, None]}]}}], "error": None}}
    out = api({"/v8/finance/chart": Resp(200, body)}).chart("AAPL", datetime(2023, 1, 1, tzinfo=UTC), datetime(2023, 12, 1, tzinfo=UTC), "1d", False)
    assert len(out["quotes"]) == 2 and out["quotes"][0]["close"] == 1.5 and out["quotes"][1]["close"] is None and out["meta"]["currency"] == "USD"
    with pytest.raises(ProviderError) as e:
        api({"/v8/": Resp(200, {"chart": {"result": None, "error": {"description": "No data found, symbol may be delisted"}}})}).chart("ZZ", datetime.now(UTC), datetime.now(UTC), "1d")
    assert e.value.code == "NOT_FOUND"


def test_fundamentals_pivot_and_key_names():
    def resp(url, params):
        assert "annualTotalRevenue" in params["type"] and params["merge"] == "false"
        return Resp(200, {"timeseries": {"result": [{"meta": {"type": ["annualTotalRevenue"]}, "annualTotalRevenue": [{"asOfDate": "2025-09-30", "periodType": "12M", "reportedValue": {"raw": 5.0}}, None]},
                                                      {"meta": {"type": ["annualEBITDA"]}, "annualEBITDA": [{"asOfDate": "2025-09-30", "reportedValue": {"raw": 2.0}}, {"asOfDate": "2024-09-30", "reportedValue": {"raw": 1.0}}]}]}})
    rows = api({"fundamentals-timeseries": resp}).fundamentals_time_series("AAPL", datetime(2020, 1, 1, tzinfo=UTC), datetime(2026, 1, 1, tzinfo=UTC), "annual", "financials")
    assert [r["date"].date().isoformat() for r in rows] == ["2024-09-30", "2025-09-30"] and rows[1]["totalRevenue"] == 5.0 and rows[1]["EBITDA"] == 2.0 and "totalRevenue" not in rows[0]


def test_search_screener_recommendations_shapes():
    a = api({"/v1/finance/search": Resp(200, {"quotes": [{"symbol": "A", "x": {"raw": 1}}], "news": [{"title": "t"}]}),
             "/screener/": Resp(200, {"finance": {"result": [{"quotes": [{"symbol": "G"}]}]}}), "/recommendationsbysymbol/": Resp(200, {"finance": {"result": [{"recommendedSymbols": [{"symbol": "B"}]}]}})})
    s = a.search("a", 5, 2)
    assert s["quotes"][0]["x"] == 1 and s["news"][0]["title"] == "t"
    assert a.screener("day_gainers", 3)["quotes"][0]["symbol"] == "G" and a.recommendations("A")[0]["recommendedSymbols"][0]["symbol"] == "B"


def test_reset_clears_cookie_and_crumb():
    d = SimpleNamespace(_cookie="c", _crumb="k")
    YfApi(d).reset()
    assert d._cookie is None and d._crumb is None


# ------------------------------------------------------------------ provider with a fake facade
def provider_with(yf):
    return YahooProvider(YahooClient(yf=yf, sleep=lambda ms: asyncio.sleep(0), random=lambda: 0.5, base_delay_ms=1, limiter=Limiter(rate_per_sec=1000, burst=1000), retries=0))


QROW = {"symbol": "AAPL", "shortName": "Apple", "currency": "USD", "regularMarketPrice": 100.0, "regularMarketChangePercent": 1.0, "marketState": "REGULAR", "exchangeDataDelayedBy": 0,
        "regularMarketTime": datetime(2026, 12, 11, 20, 0, tzinfo=UTC), "fullExchangeName": "NasdaqGS", "quoteType": "EQUITY", "exchangeTimezoneName": "America/New_York"}


async def test_get_stats_ok_partial_and_not_found():
    good = SimpleNamespace(quote=lambda s: [QROW], quote_summary=lambda s, m: {"price": {"currency": "USD"}, "summaryDetail": {"forwardPE": 20}, "defaultKeyStatistics": {}, "financialData": {}})
    r = await provider_with(good).get_stats("aapl")
    assert r["status"] == "ok" and r["data"]["metrics"]["forwardPE"]["value"] == 20 and r["data"]["symbol"] == "AAPL"

    def bad_summary(s, m):
        raise ProviderError("UPSTREAM", "boom")
    part = await provider_with(SimpleNamespace(quote=lambda s: [QROW], quote_summary=bad_summary)).get_stats("AAPL")
    assert part["status"] == "partial" and part["missing"] and part["data"]["metrics"]["price"]["value"] == 100.0
    with pytest.raises(ProviderError) as e:
        await provider_with(SimpleNamespace(quote=lambda s: [], quote_summary=bad_summary)).get_stats("ZZZ")
    assert e.value.code == "NOT_FOUND"


def fts_rows(dates):
    return [{"date": datetime.fromisoformat(d + "T00:00:00+00:00"), "totalRevenue": 100.0, "operatingIncome": 30.0, "netIncome": 20.0, "netIncomeCommonStockholders": 20.0, "ordinarySharesNumber": 10.0} for d in dates]


async def test_get_statements_partial_unavailable_and_validation():
    def fts(sym, p1, p2, type_, module):
        if module == "cash-flow":
            raise ProviderError("UPSTREAM", "no cash flow")
        return fts_rows(["2025-09-30", "2024-09-30"])
    yf = SimpleNamespace(fundamentals_time_series=fts, quote_summary=lambda s, m: {"financialData": {"financialCurrency": "USD"}, "price": {"currency": "USD"}, "earningsHistory": {"history": []}})
    r = await provider_with(yf).get_statements("AAPL", "income", "annual")
    assert r["status"] == "partial" and r["missing"] == ["cash-flow"] and r["asOf"] == "2025-09-30" and r["data"]["rows"][0]["values"]["eps"] == 2.0
    empty = SimpleNamespace(fundamentals_time_series=lambda *a: [], quote_summary=lambda s, m: {})
    u = await provider_with(empty).get_statements("TMPV.NS", "cashflow", "quarterly")
    assert u["status"] == "unavailable" and "quarterly cash flow is often missing" in u["reason"]
    assert (await provider_with(empty).get_statements("AAPL", "weird", "annual"))["status"] == "unavailable"
    assert (await provider_with(empty).get_statements("AAPL", "income", "daily"))["status"] == "unavailable"


async def test_about_fundamentals_quotes_search_news_screener():
    yf = SimpleNamespace(
        quote_summary=lambda s, m: {"price": {"symbol": "AAPL", "longName": "Apple Inc.", "exchangeName": "NasdaqGS", "currency": "USD"}, "assetProfile": {"sector": "Tech", "companyOfficers": [{"name": "T Cook", "title": "CEO"}]},
                                    "financialData": {}, "summaryDetail": {}, "defaultKeyStatistics": {}, "majorHoldersBreakdown": {}},
        quote=lambda syms: [QROW], search=lambda q, qc, nc: {"quotes": [{"symbol": "AAPL"}], "news": [{"uuid": "u", "title": "T", "link": "https://x", "publisher": "P", "providerPublishTime": 1796983746}]},
        screener=lambda sid, n: {"quotes": [QROW, {"symbol": "NOPRICE"}]}, recommendations=lambda s: [{"recommendedSymbols": [{"symbol": "MSFT"}]}])
    p = provider_with(yf)
    ab = await p.get_about("AAPL")
    assert ab["status"] == "ok" and ab["data"]["ceo"] == "T Cook"
    assert (await p.get_fundamentals("AAPL"))["status"] == "ok"
    assert (await p.quotes(["aapl", "AAPL"]))[0]["symbol"] == "AAPL" and await p.quotes([]) == []
    assert (await p.search_listings("a"))["news"][0]["title"] == "T" and (await p.news("a"))[0]["url"] == "https://x"
    assert [q["symbol"] for q in await p.screener("gainers")] == ["AAPL"] and await p.recommendations("AAPL") == ["MSFT"]
    with pytest.raises(ProviderError):
        await p.screener("weird")
    assert p.telemetry()["circuitOpen"] is False
    noprof = provider_with(SimpleNamespace(quote_summary=lambda s, m: {"price": {"symbol": "X"}}))
    assert (await noprof.get_about("X"))["status"] == "partial"
    assert (await provider_with(SimpleNamespace(quote_summary=lambda s, m: {"price": None})).get_about("X"))["status"] == "unavailable"


async def test_chart_ohlcv_1d_gets_previous_close_and_errors():
    q = [{"date": datetime(2026, 12, 11, 14, 30, tzinfo=UTC), "close": 1.0, "open": 1, "high": 1, "low": 1, "volume": 1}]
    yf = SimpleNamespace(chart=lambda *a, **k: {"meta": {"currency": "USD", "exchangeTimezoneName": "America/New_York"}, "quotes": q}, quote_summary=lambda s, m: {"price": {"regularMarketPreviousClose": 0.9}})
    r = await provider_with(yf).get_chart_ohlcv("aapl", "1D")
    assert r["previousClose"] == 0.9 and r["points"][0]["c"] == 1.0 and r["asOf"] == "2026-12-11T14:30:00.000Z"
    with pytest.raises(ProviderError) as e:
        await provider_with(yf).get_chart_ohlcv("AAPL", "2W")
    assert e.value.code == "BAD_REQUEST"
    with pytest.raises(ProviderError) as e2:
        await provider_with(SimpleNamespace(chart=lambda *a, **k: {"meta": {}, "quotes": []})).get_chart_ohlcv("AAPL", "1M")
    assert e2.value.code == "NOT_FOUND"
