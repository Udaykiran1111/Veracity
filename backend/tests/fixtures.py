"""Evidence-builder inputs (port of backend/test/fixtures/evidenceInput.js). mk_input() = a healthy large-cap US company."""
import copy
from datetime import datetime, UTC

from app.util import iso_ms


def env(data, status="ok"):
    return {"data": data, "status": status, "provider": "yahoo", "fetchedAt": "2026-12-11T20:00:00Z", "asOf": None}


def unavailable(reason="nothing"):
    return {"data": None, "status": "unavailable", "provider": "yahoo", "fetchedAt": "2026-12-11T20:00:00Z", "asOf": None, "reason": reason}


def m(value):
    return {"value": value}


def income_row(year, **o):
    k = year - 2022
    return {"periodEnd": f"{year}-09-30", "fiscalYear": year, "flags": {"discontinuedOperations": False}, "meta": {},
            "values": {"revenue": 400e9 * (1 + k * 0.05), "netIncome": 100e9 * (1 + k * 0.06), "operatingIncome": 120e9 * (1 + k * 0.05),
                       "interestExpense": 3e9, "ebitda": 140e9, "eps": 6, **o}}


def bal_row(year, **o):
    return {"periodEnd": f"{year}-09-30", "fiscalYear": year, "meta": {}, "flags": {}, "values": {"totalDebt": 100e9, "totalEquity": 70e9, "cashAndShortTermInvestments": 60e9, **o}}


def cf_row(year, **o):
    return {"periodEnd": f"{year}-09-30", "fiscalYear": year, "meta": {}, "flags": {}, "values": {"operatingCashFlow": 110e9, "capitalExpenditure": -10e9, "freeCashFlow": 100e9, **o}}


def chart_points(n=260, start=100, step=0.2):
    t0 = datetime(2026, 12, 10, tzinfo=UTC).timestamp() * 1000
    out = []
    for i in range(n):
        c = start + i * step
        out.append({"t": iso_ms(t0 - (n - 1 - i) * 864e5), "o": c, "h": c + 1, "l": c - 1, "c": c, "v": 1e6})
    return out


def mk_input(**o):
    base = {
        "symbol": "TEST", "fetchedAt": "2026-12-11T20:00:00Z",
        "stats": env({"symbol": "TEST", "currency": "USD", "financialCurrency": "USD", "exchange": "NasdaqGS", "quoteTime": "2026-12-11T19:59:00Z",
                      "metrics": {"price": m(150), "changePercent": m(1.2), "previousClose": m(148), "marketCap": m(2.4e12), "averageVolume": m(5e7), "yearHigh": m(170),
                                  "yearLow": m(110), "sharesOutstanding": m(16e9), "beta": m(1.1), "epsTTM": m(6.5), "peTTM": m(23), "forwardPE": m(21), "priceToBook": m(9)}}),
        "about": env({"sector": "Technology", "industry": "Consumer Electronics", "country": "United States", "employees": 160000, "currency": "USD", "exchange": "NMS"}),
        "fundamentals": env({"keyStats": {"priceToSales": 6, "evToEbitda": 17, "pegRatio": 2, "grossMargin": 0.46, "operatingMargin": 0.31, "profitMargin": 0.26, "ebitdaMargin": 0.34,
                                          "roe": 1.5, "roa": 0.22, "revenueGrowth": 0.06, "earningsGrowth": 0.09, "currentRatio": 1.2, "quickRatio": 1.1, "debtToEquity": 150, "freeCashFlow": 95e9},
                             "ownership": {"insiderOwnership": 0.1, "institutionalOwnership": 62, "institutionsCount": 6000},
                             "dividend": {"dividendYield": 0.5, "dividendRate": 1, "payoutRatio": 15}, "financialCurrency": "USD", "priceCurrency": "USD"}),
        "statements": {
            "income": env({"currency": "USD", "rows": [income_row(y) for y in (2026, 2025, 2024, 2023)]}),
            "balance": env({"currency": "USD", "rows": [bal_row(y) for y in (2026, 2025, 2024, 2023)]}),
            "cashflow": env({"currency": "USD", "rows": [cf_row(y) for y in (2026, 2025, 2024, 2023)]}),
        },
        "chart": {"currency": "USD", "points": chart_points()},
        "peers": env({"matchLevel": "industry", "peers": [{"symbol": s, "pe": pe} for s, pe in [("A", 18), ("B", 20), ("C", 22), ("D", 30), ("E", None)]]}),
        "news": env({"items": [{"title": t, "url": f"https://n.example/{i}", "source": "yahoo", "publisher": "Wire", "publishedAt": "2026-12-10T10:00:00Z"} for i, t in enumerate(
            ["Company beats estimates and raises dividend", "Company wins contract", "Shares rally after strong results", "Regulator opens probe into company",
             "Company expands in Asia", "Quarterly update published"])]}),
    }
    base.update(o)
    return copy.deepcopy(base)


def all_missing():
    return {"symbol": "NONE", "fetchedAt": "2026-12-11T20:00:00Z", "stats": unavailable(), "about": unavailable(), "fundamentals": unavailable(),
            "statements": {"income": unavailable(), "balance": unavailable(), "cashflow": unavailable()}, "chart": None, "peers": unavailable(), "news": unavailable()}
