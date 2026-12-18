"""Ports of backend/test mappers, chart, freshness and stocks (provider builders) tests."""
import re
from datetime import datetime, UTC

import pytest

from app.freshness import describe, poll_interval_ms, to_view
from app.providers.envelope import metric, ok, partial, unavailable
from app.providers.yahoo import mappers as M
from app.providers.yahoo.chart import normalize_chart, plan_range, session_date
from app.providers.yahoo.provider import build_about, build_stats, build_statements


def d(s):
    return datetime.fromisoformat(s + "T00:00:00+00:00")


def dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


AAPL_income = {"date": d("2026-09-30"), "operatingRevenue": 478834000000, "grossProfit": 233602000000, "operatingIncome": 158063000000, "netIncome": 132175000000,
               "costOfRevenue": 245232000000, "researchAndDevelopment": 45765000000, "sellingGeneralAndAdministration": 29774000000}
MSFT_income = {"date": d("2026-06-30"), "operatingRevenue": 331839000000, "netIncome": 133749000000, "interestExpense": 3051000000, "grossProfit": 225465000000, "operatingIncome": 155237000000}
AAPL_summary = {"price": {"regularMarketPrice": 340.77, "currency": "USD", "exchangeName": "NasdaqGS", "marketCap": 4920887476224},
                "summaryDetail": {"trailingPE": 37.947662, "forwardPE": 32.230392, "beta": 1.071, "dividendYield": 0.0032},
                "defaultKeyStatistics": {"trailingEps": 8.98}, "financialData": {"totalRevenue": 478833999872, "currentRatio": 1.023, "grossMargins": 0.48786, "returnOnEquity": 1.42257},
                "majorHoldersBreakdown": {"insidersPercentHeld": 0.01686, "institutionsPercentHeld": 0.66537005, "institutionsFloatPercentHeld": 0.67678, "institutionsCount": 7805}}
TMPV_summary = {"price": {"regularMarketPrice": 266.65, "currency": "INR", "exchangeName": "NSE"}, "summaryDetail": {"beta": 0.825}, "defaultKeyStatistics": {"trailingEps": -6.68},
                "financialData": {"currentRatio": 0.891}, "majorHoldersBreakdown": {"insidersPercentHeld": 0.44085, "institutionsPercentHeld": 0.2687}}
EMPTY = {"price": {}, "summaryDetail": {}, "defaultKeyStatistics": {}, "financialData": {}, "majorHoldersBreakdown": {}}


# ------------------------------------------------------------------ mappers
def test_num_first_never_zero():
    assert M.num(None) is None and M.num(float("nan")) is None and M.num("12") is None and M.num(True) is None
    assert M.num(0) == 0 and M.first(None, None, 5) == 5 and M.first(None, None) is None


def test_income_mapping():
    r = M.map_income(AAPL_income)
    assert r["revenue"] == 478834000000 and r["netIncome"] == 132175000000 and r["eps"] is None and r["interestExpense"] is None and r["fiscalYear"] == "2026"
    assert M.map_income(MSFT_income)["interestExpense"] == 3051000000
    empty = M.map_income({})
    for k in ["revenue", "netIncome", "eps", "grossProfit", "operatingIncome", "interestExpense"]:
        assert empty[k] is None, k


def test_ownership_scaled_to_percent():
    o = M.map_ownership(AAPL_summary)
    assert abs(o["insiderOwnership"] - 1.686) < 1e-9 and abs(o["institutionalOwnership"] - 66.537005) < 1e-9 and o["institutionsCount"] == 7805
    none = M.map_ownership(EMPTY)
    assert none["insiderOwnership"] is None and none["institutionalOwnership"] is None


def test_ratios_missing_is_null():
    assert M.map_ratios({})["currentRatio"] is None
    assert M.map_ratios(AAPL_summary["financialData"])["currentRatio"] == 1.023


def test_quote_indian_keeps_inr():
    q = M.map_quote("tmpv.ns", TMPV_summary)
    assert q["symbol"] == "TMPV.NS" and q["currency"] == "INR" and q["price"] == 266.65 and q["pe"] is None and q["eps"] == -6.68 and q["marketCap"] is None


def test_profile_no_invented_defaults():
    p = M.map_profile("XYZ", EMPTY)
    for k in ("country", "exchange", "ceo", "description", "price", "beta", "marketCap"):
        assert p[k] is None, k


def test_percent_conversion_keeps_null():
    assert M.map_dividend(EMPTY)["dividendYield"] is None
    assert abs(M.map_dividend(AAPL_summary)["dividendYield"] - 0.32) < 1e-9


def test_date_helpers():
    assert M.iso_date(datetime(2026, 9, 30, tzinfo=UTC)) == "2026-09-30" and M.iso_date("2026-09-30") == "2026-09-30" and M.iso_date(None) is None
    assert M.to_iso(1796983746) == "2026-12-11T10:09:06.000Z" and M.to_iso(None) is None and M.to_iso("garbage") is None


def test_news_item_mapping():
    n = M.map_news_item({"uuid": "u", "title": " T ", "publisher": "P", "link": "https://x", "providerPublishTime": 1796983746, "thumbnail": {"resolutions": [{"url": "https://i"}]}, "relatedTickers": ["A"]})
    assert n == {"id": "u", "title": "T", "publisher": "P", "url": "https://x", "publishedAt": "2026-12-11T10:09:06.000Z", "thumbnail": "https://i", "relatedTickers": ["A"]}


# ------------------------------------------------------------------ chart
def test_plan_range():
    for k in ["1D", "5D", "1M", "6M", "YTD", "1Y", "5Y", "MAX", "1d", "ytd"]:
        assert plan_range(k), k
    assert plan_range("2W") is None and plan_range(None) is None
    now = dt("2026-12-11T15:00:00Z")
    assert plan_range("YTD", now)["period1"].date().isoformat() == "2026-01-01"
    p = plan_range("1D", now)
    assert p["interval"] == "5m" and p["sessions"] == 1


def test_normalize_chart_drops_missing_close_keeps_zero():
    plan = plan_range("1M")
    out = normalize_chart([{"date": dt("2026-12-01T14:30:00Z"), "open": 1, "high": 3, "low": 0.5, "close": 2, "volume": 100},
                           {"date": dt("2026-12-02T14:30:00Z"), "open": None, "high": None, "low": None, "close": None, "volume": None},
                           {"date": dt("2026-12-03T14:30:00Z"), "close": 0, "volume": 0}], {"currency": "USD", "exchangeTimezoneName": "America/New_York"}, plan)
    assert len(out["points"]) == 2
    assert out["points"][0] == {"t": "2026-12-01T14:30:00.000Z", "o": 1, "h": 3, "l": 0.5, "c": 2, "v": 100}
    assert out["points"][1]["c"] == 0 and out["points"][1]["o"] is None and out["currency"] == "USD"


def test_1d_keeps_latest_session_in_exchange_tz():
    plan = plan_range("1D")

    def mk(iso, c):
        return {"date": dt(iso), "close": c, "volume": 1}
    out = normalize_chart([mk("2026-12-10T20:55:00Z", 1), mk("2026-12-11T14:30:00Z", 2), mk("2026-12-11T14:35:00Z", 3)], {"exchangeTimezoneName": "America/New_York"}, plan)
    assert [p["c"] for p in out["points"]] == [2, 3]
    assert session_date("2026-12-11T03:45:00Z", "Asia/Kolkata") == "2026-12-11"


# ------------------------------------------------------------------ freshness
NOW = dt("2026-12-11T18:00:00Z").timestamp() * 1000


def q(**o):
    return {"marketState": "REGULAR", "delayMinutes": 0, "quoteTime": "2026-12-11T17:59:50Z", **o}


def test_live_only_when_open_and_delay_zero():
    r = describe(q(), NOW)
    assert (r["freshness"], r["label"], r["stale"]) == ("live", "Live", False)
    r = describe(q(delayMinutes=15), NOW)
    assert (r["freshness"], r["label"]) == ("delayed", "Delayed (15 min)")
    assert describe(q(delayMinutes=None), NOW)["freshness"] == "delayed"


def test_closed_never_live_and_not_stale():
    r = describe(q(marketState="POSTPOST", delayMinutes=15, quoteTime="2026-12-11T10:09:06Z"), NOW)
    assert (r["freshness"], r["state"], r["label"], r["stale"]) == ("closed", "closed", "Closed", False)


def test_sessions_labels_stale_and_unknown():
    assert describe(q(marketState="PRE", delayMinutes=0), NOW)["label"] == "Pre-market · Live"
    assert re.search(r"After-hours · Delayed", describe(q(marketState="POST", delayMinutes=15), NOW)["label"])
    assert describe(q(quoteTime="2026-12-11T17:50:00Z"), NOW)["stale"] is True
    assert describe(q(marketState="WEIRD"), NOW)["freshness"] == "unknown"


def test_poll_intervals():
    assert poll_interval_ms({"freshness": "closed"}) == 300000
    assert poll_interval_ms({"freshness": "live", "state": "open", "delayMinutes": 0}) == 5000
    assert poll_interval_ms({"freshness": "delayed", "state": "open", "delayMinutes": 15}) == 10000
    assert poll_interval_ms({"freshness": "delayed", "state": "pre", "delayMinutes": 15}) == 30000


def test_timezone_travels_to_view():
    v = to_view(M.map_market_quote({"symbol": "TMPV.NS", "regularMarketTime": d("2026-12-11"), "exchangeTimezoneName": "Asia/Kolkata", "exchangeTimezoneShortName": "IST", "marketState": "CLOSED"}))
    assert v["timezone"] == "Asia/Kolkata" and v["timezoneShort"] == "IST"
    assert to_view(M.map_market_quote({"symbol": "X"}))["timezone"] is None


# ------------------------------------------------------------------ envelope + stats/statements/about builders
def test_envelopes():
    a = ok({"x": 1}, asOf="2026-01-01")
    assert (a["status"], a["provider"], a["asOf"]) == ("ok", "yahoo", "2026-01-01") and a["fetchedAt"]
    assert partial({"x": 1}, ["earnings"])["missing"] == ["earnings"]
    u = unavailable("nope")
    assert u["data"] is None and u["status"] == "unavailable" and u["reason"] == "nope"


def test_metric_semantics():
    assert metric(None)["value"] is None and metric(float("nan"))["value"] is None and metric(0)["value"] == 0
    m = metric(5, derived={"formula": "a / b", "inputs": {"a": 10, "b": 2}, "approximate": True})
    assert (m["derived"], m["source"], m["formula"], m["approximate"]) == (True, "derived", "a / b", True)


def test_stats_real_values_nulls_units():
    s = build_stats(quote={"symbol": "TMPV.NS", "shortName": "TATA MOTORS PASS VEH LTD", "currency": "INR", "regularMarketPrice": 266.65, "regularMarketChangePercent": 3.35,
                           "epsTrailingTwelveMonths": -6.68, "marketState": "POSTPOST", "regularMarketTime": d("2026-12-11")},
                    summary={"dividendYield": 0.0116, "beta": 0.825}, key_stats={}, financial={"ebitda": 173.3e9, "financialCurrency": "INR"}, price={"currency": "INR"})
    m = s["metrics"]
    assert m["price"]["value"] == 266.65 and m["peTTM"]["value"] is None and m["epsTTM"]["value"] == -6.68
    assert abs(m["dividendYield"]["value"] - 1.16) < 1e-9 and m["dividendYield"]["unit"] == "percent" and m["ebitdaTTM"]["currency"] == "INR"
    assert m["marketCap"]["value"] is None and m["forwardPE"]["value"] is None
    assert s["freshness"]["freshness"] == "closed" and s["freshness"]["label"] == "Closed"


def income_row(date, **o):
    return {"date": d(date), "operatingRevenue": 100, "operatingIncome": 30, "netIncome": 20, "netIncomeCommonStockholders": 20, **o}


def bal(date, shares):
    return {"date": d(date), "ordinarySharesNumber": shares}


def cf(date, da):
    return {"date": d(date), "depreciationAndAmortization": da}


def test_ebitda_normalized_derived_unavailable():
    r = build_statements("income", "annual", {"financials": [income_row("2026-09-30", normalizedEBITDA=55), income_row("2025-09-30"), income_row("2024-09-30", operatingIncome=None)], "balance": [],
                                              "cashflow": [cf("2025-09-30", 7)]}, financial_currency="USD", price_currency="USD")
    a, b, c = r["rows"]
    assert a["values"]["ebitda"] == 55 and a["meta"]["ebitda"]["source"] == "yahoo.normalizedEBITDA"
    assert b["values"]["ebitda"] == 37 and b["meta"]["ebitda"]["derived"] is True and b["meta"]["ebitda"]["formula"] == "operatingIncome + depreciationAndAmortization"
    assert b["meta"]["ebitda"]["inputs"] == {"operatingIncome": 30, "depreciationAndAmortization": 7}
    assert c["values"]["ebitda"] is None and c["meta"]["ebitda"]["unavailable"]


def test_quarterly_eps_from_earnings_history():
    r = build_statements("income", "quarterly", {"financials": [income_row("2026-09-30"), income_row("2025-06-30")]},
                         earnings_history=[{"quarter": d("2026-09-30"), "epsActual": 0.7244}, {"quarter": d("2025-12-31"), "epsActual": -6.27}], financial_currency="INR", price_currency="INR")
    assert r["rows"][0]["values"]["eps"] == 0.7244 and r["rows"][0]["meta"]["eps"]["source"] == "yahoo.earningsHistory" and r["rows"][0]["meta"]["eps"]["reported"] is True
    assert r["rows"][1]["values"]["eps"] is None


def test_annual_eps_derived_and_blocked():
    rows = {"financials": [income_row("2026-03-31", netIncomeCommonStockholders=900)], "balance": [bal("2026-03-31", 100)]}
    good = build_statements("income", "annual", rows, financial_currency="INR", price_currency="INR")["rows"][0]
    assert good["values"]["eps"] == 9 and good["meta"]["eps"]["derived"] is True and good["meta"]["eps"]["inputs"] == {"netIncomeCommonStockholders": 900, "ordinarySharesNumber": 100}
    assert good["meta"]["eps"]["approximate"] is True
    mismatch = build_statements("income", "annual", rows, financial_currency="USD", price_currency="INR")["rows"][0]
    assert mismatch["values"]["eps"] is None and re.search(r"currency", mismatch["meta"]["eps"]["unavailable"], re.I)
    disc = build_statements("income", "annual", {"financials": [income_row("2026-03-31", netIncomeDiscontinuousOperations=-5e9)], "balance": [bal("2026-03-31", 100)]},
                            financial_currency="INR", price_currency="INR")["rows"][0]
    assert disc["values"]["eps"] is None and re.search(r"Discontinued", disc["meta"]["eps"]["unavailable"]) and disc["flags"]["discontinuedOperations"] is True


def test_balance_cashflow_sorted_capped_nulls():
    r = build_statements("balance", "annual", {"balance": [{"date": d(f"202{i}-12-31"), "totalAssets": 10 + i} for i in range(7)]})
    assert len(r["rows"]) == 5 and r["rows"][0]["periodEnd"] == "2026-12-31" and r["rows"][0]["values"]["inventory"] is None and r["rows"][0]["values"]["totalAssets"] == 16
    c = build_statements("cashflow", "quarterly", {"cashflow": [cf("2026-09-30", 3)]})
    assert c["rows"][0]["values"]["freeCashFlow"] is None


def test_about_no_defaults():
    a = build_about({"sector": "Energy"}, {"symbol": "X", "longName": "X Ltd"})
    assert a["name"] == "X Ltd" and a["ceo"] is None and a["employees"] is None and a["address"] is None and a["officers"] == []


@pytest.mark.parametrize("v", [0, 0.0])
def test_zero_is_data(v):
    assert M.num(v) == 0
