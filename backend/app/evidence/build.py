"""Pure evidence builder: provider output -> Evidence[]. No I/O, no clocks (fetchedAt is passed in), no defaults to 0.
Derived items always carry derived/formula/inputs. Ratios mixing price currency with statement currency are refused
(status "not_comparable"). Faithful port of backend/src/evidence/build.js."""
import math
import re
from urllib.parse import quote

from ..util import g, is_num, js_round_to, or_, parse_ms, seq_sum
from .model import make_evidence, summarize
from .tone import FORECAST, tone

BANK = re.compile(r"\b(bank|banks|credit services|insurance|capital markets|mortgage finance|asset management|financial)\b", re.I)
LISTING = re.compile(r"\b(stock|share) price\b[^.]{0,40}\b(today|live|quote|history|nse|bse)\b|quote and history|\bstock price, news\b|\blive\b[^.]{0,12}$", re.I)
DAY = 864e5


def times100(v): return v * 100 if is_num(v) else None
def div(a, b): return a / b if is_num(a) and is_num(b) and b != 0 else None


def pct_of(a, b):
    r = div(a, b)
    return None if r is None else r * 100


def median(arr):
    a = sorted(x for x in arr if is_num(x))
    if not a:
        return None
    m = len(a) // 2
    return a[m] if len(a) % 2 else (a[m - 1] + a[m]) / 2


def rnd(v, d=4):
    return js_round_to(v, d)


def rows_of(env):
    if env and env.get("status") != "unavailable" and env.get("data"):
        return env["data"].get("rows") or []
    return []


def meta_of(row, f):
    return g(row, "meta", f) or {}


def build_evidence(inp: dict) -> dict:
    symbol, fetched_at = inp["symbol"], inp.get("fetchedAt")
    sym = quote(symbol, safe="-_.!~*'()")

    def url(p=""):
        return f"https://finance.yahoo.com/quote/{sym}/{p}" if p else f"https://finance.yahoo.com/quote/{sym}/"

    st = g(inp, "stats", "data")
    abt = g(inp, "about", "data")
    fun = g(inp, "fundamentals", "data")
    stm = inp.get("statements") or {}
    income, balance, cash = rows_of(stm.get("income")), rows_of(stm.get("balance")), rows_of(stm.get("cashflow"))
    price_cur = or_(g(st, "currency"), g(fun, "priceCurrency"), g(abt, "currency"), None)
    fin_cur = or_(g(stm, "income", "data", "currency"), g(fun, "financialCurrency"), g(st, "financialCurrency"), None)
    same_cur = bool(price_cur) and bool(fin_cur) and price_cur == fin_cur
    industry, sector = g(abt, "industry") or None, g(abt, "sector") or None
    is_bank = bool(industry and BANK.search(industry)) or sector == "Financial Services"
    items, caveats = [], []

    def E(id, cat, label, value, **o):
        opts = {"fetchedAt": fetched_at, "sourceUrl": o.get("sourceUrl") or url(o.get("page") or ""), **o}
        e = make_evidence(id, cat, label, value, opts)
        items.append(e)
        return e

    as_of_stats = g(st, "quoteTime")

    # ---- profile
    E("profile.sector", "profile", "Sector", sector, unit="text", source="yahoo.assetProfile", page="profile")
    E("profile.industry", "profile", "Industry", industry, unit="text", source="yahoo.assetProfile", page="profile")
    E("profile.country", "profile", "Country", g(abt, "country"), unit="text", source="yahoo.assetProfile", page="profile")
    E("profile.employees", "profile", "Full-time employees", g(abt, "employees"), unit="count", source="yahoo.assetProfile", page="profile")
    E("profile.exchange", "profile", "Exchange", or_(g(st, "exchange"), g(abt, "exchange"), None), unit="text", source="yahoo.quote")

    # ---- quote
    def mv(k):
        return g(st, "metrics", k, "value")

    def Q(id, label, k, unit, **o):
        return E(id, "quote", label, mv(k), **{"unit": unit, "currency": price_cur, "source": "yahoo.quote", "asOf": as_of_stats, **o})
    Q("quote.price", "Price", "price", "currency")
    Q("quote.change_pct", "Change today", "changePercent", "percent")
    Q("quote.previous_close", "Previous close", "previousClose", "currency")
    Q("quote.market_cap", "Market capitalisation", "marketCap", "currency")
    Q("quote.avg_volume", "Average volume (3 months)", "averageVolume", "shares")
    Q("quote.week52_high", "52-week high", "yearHigh", "currency")
    Q("quote.week52_low", "52-week low", "yearLow", "currency")
    E("quote.shares_outstanding", "quote", "Shares outstanding", mv("sharesOutstanding"), unit="shares", source="yahoo.defaultKeyStatistics", asOf=fetched_at, page="key-statistics")
    E("quote.beta", "quote", "Beta", mv("beta"), unit="number", source="yahoo.summaryDetail", asOf=fetched_at, page="key-statistics")

    # ---- valuation
    eps, pe = mv("epsTTM"), mv("peTTM")
    E("valuation.eps_ttm", "valuation", "EPS (trailing twelve months)", eps, unit="currency", currency=price_cur, source="yahoo.quote", asOf=as_of_stats, page="key-statistics")
    if pe is None and is_num(eps) and eps <= 0:
        E("valuation.pe_ttm", "valuation", "P/E (trailing twelve months)", None, unit="ratio", status="not_meaningful",
          reason=f"Trailing EPS is {'negative' if eps < 0 else 'zero'}, so P/E has no useful value", rawValue=eps, source="yahoo.quote", asOf=as_of_stats, page="key-statistics")
    else:
        E("valuation.pe_ttm", "valuation", "P/E (trailing twelve months)", pe, unit="ratio", source="yahoo.quote", asOf=as_of_stats, page="key-statistics")
    E("valuation.forward_pe", "valuation", "Forward P/E (provider figure, based on analyst consensus)", mv("forwardPE"), unit="ratio", source="yahoo.summaryDetail", asOf=fetched_at,
      page="key-statistics", note="Provider-reported; based on third-party earnings forecasts. Shown for context, not used by the scorecard.")
    E("valuation.price_to_book", "valuation", "Price / book", mv("priceToBook"), unit="ratio", source="yahoo.defaultKeyStatistics", asOf=fetched_at, page="key-statistics")
    E("valuation.price_to_sales", "valuation", "Price / sales (TTM)", g(fun, "keyStats", "priceToSales"), unit="ratio", source="yahoo.summaryDetail", asOf=fetched_at, page="key-statistics")
    E("valuation.ev_to_ebitda", "valuation", "Enterprise value / EBITDA", g(fun, "keyStats", "evToEbitda"), unit="ratio", source="yahoo.defaultKeyStatistics", asOf=fetched_at, page="key-statistics")
    E("valuation.peg", "valuation", "PEG ratio (provider figure)", g(fun, "keyStats", "pegRatio"), unit="ratio", source="yahoo.defaultKeyStatistics", asOf=fetched_at,
      page="key-statistics", note="Provider-reported; uses third-party growth forecasts. Context only.")

    peer_data = g(inp, "peers", "data")
    peer_pes = [p for p in ((peer_data or {}).get("peers") or []) if is_num(p.get("pe")) and p["pe"] > 0]
    peer_med = median([p["pe"] for p in peer_pes]) if len(peer_pes) >= 3 else None
    E("peers.count", "peers", "Peer companies found", len(peer_data["peers"]) if peer_data else None, unit="count", source="universe+yahoo.quote", asOf=fetched_at, sourceUrl=url())
    E("peers.match_level", "peers", "Peer match level", g(peer_data, "matchLevel"), unit="text", source="universe", sourceUrl=url(), note="industry = same industry; sector = looser match")
    E("peers.list", "peers", "Peer symbols", ", ".join(p["symbol"] for p in peer_data["peers"]) if peer_data else None, unit="text", source="universe", sourceUrl=url())
    E("peers.median_pe", "peers", "Median P/E of peers (positive P/E only, at least 3)", peer_med, unit="ratio", derived=True,
      formula="median(trailing P/E of peers with P/E > 0); requires at least 3", source="derived", asOf=fetched_at, sourceUrl=url(),
      inputs={p["symbol"]: rnd(p["pe"], 2) for p in peer_pes}, reason=f"Fewer than 3 peers have a positive P/E ({len(peer_pes)})" if peer_data else "No peer data")
    industry_match = g(peer_data, "matchLevel") == "industry"
    pe_rel = pe / peer_med if is_num(pe) and pe > 0 and is_num(peer_med) and industry_match else None
    loose = is_num(pe) and pe > 0 and is_num(peer_med) and not industry_match
    extra = {}
    if loose:
        extra = {"status": "not_comparable", "reason": f"Peers matched only at {peer_data['matchLevel']} level (not the same industry), so a P/E comparison would be misleading"}
    if not is_num(pe) and is_num(eps) and eps <= 0:
        extra = {"status": "not_meaningful", "reason": "Company P/E is not meaningful (non-positive earnings)"}
    E("valuation.pe_vs_peers", "valuation", "P/E relative to peer median (1.0 = same as peers)", None if pe_rel is None else rnd(pe_rel, 3), unit="ratio", derived=True,
      formula="peTTM / median peer P/E", inputs={"peTTM": pe, "medianPeerPE": peer_med}, source="derived", asOf=fetched_at, sourceUrl=url(),
      **{"reason": "Company P/E not available or not meaningful" if not is_num(pe) else "No peer median available", **extra})

    # ---- profitability
    ks = g(fun, "keyStats") or {}

    def PR(id, label, v):
        return E(id, "profitability", label, times100(v), unit="percent", source="yahoo.financialData", asOf=fetched_at, page="key-statistics",
                 note="Trailing twelve months; Yahoo reports a fraction, shown as a percentage")
    PR("profitability.gross_margin", "Gross margin (TTM)", ks.get("grossMargin"))
    PR("profitability.operating_margin", "Operating margin (TTM)", ks.get("operatingMargin"))
    PR("profitability.net_margin", "Net profit margin (TTM)", ks.get("profitMargin"))
    PR("profitability.ebitda_margin", "EBITDA margin (TTM)", ks.get("ebitdaMargin"))
    PR("profitability.roe", "Return on equity (TTM)", ks.get("roe"))
    PR("profitability.roa", "Return on assets (TTM)", ks.get("roa"))

    i0 = income[0] if len(income) > 0 else None
    i1 = income[1] if len(income) > 1 else None
    i3 = income[3] if len(income) > 3 else None

    def fy(r):
        return f"FY{or_(r.get('fiscalYear'), str(r.get('periodEnd'))[:4])} (ending {r.get('periodEnd')})" if r else "latest fiscal year"

    def stmt(id, cat, label, v, row, unit, **o):
        return E(id, cat, label, v, **{"unit": unit, "currency": fin_cur, "source": "yahoo.fundamentalsTimeSeries", "asOf": g(row, "periodEnd"), "page": o.get("page") or "financials", **o})

    stmt("profitability.revenue_fy", "profitability", f"Revenue, {fy(i0)}", g(i0, "values", "revenue"), i0, "currency")
    stmt("profitability.net_income_fy", "profitability", f"Net income, {fy(i0)}", g(i0, "values", "netIncome"), i0, "currency")
    m = meta_of(i0, "ebitda")
    ebitda_v = g(i0, "values", "ebitda")
    stmt("profitability.ebitda_fy", "profitability", f"EBITDA, {fy(i0)}", ebitda_v, i0, "currency",
         status="not_applicable" if is_bank and not is_num(ebitda_v) else None,
         reason="EBITDA is not reported for banks and insurers" if is_bank else m.get("unavailable"), note=m.get("note"),
         **({"derived": True, "formula": m.get("formula"), "inputs": m.get("inputs")} if m.get("derived") else {}))
    m = meta_of(i0, "eps")
    stmt("profitability.eps_fy", "profitability", f"EPS, {fy(i0)}", g(i0, "values", "eps"), i0, "currency",
         currency=or_(m.get("currency"), price_cur, None), reason=m.get("unavailable"),
         **({"derived": True, "formula": m.get("formula"), "inputs": m.get("inputs"), "approximate": True, "note": m.get("note")} if m.get("derived") else {}))

    def opm(r):
        return pct_of(g(r, "values", "operatingIncome"), g(r, "values", "revenue"))
    E("profitability.operating_margin_fy", "profitability", f"Operating margin, {fy(i0)}", None if opm(i0) is None else rnd(opm(i0), 2), unit="percent", derived=True,
      formula="operatingIncome / revenue × 100", inputs={"operatingIncome": g(i0, "values", "operatingIncome"), "revenue": g(i0, "values", "revenue")},
      source="derived", asOf=g(i0, "periodEnd"), page="financials")
    dpp = opm(i0) - opm(i1) if opm(i0) is not None and opm(i1) is not None else None
    comparable = not (g(i0, "flags", "discontinuedOperations") or g(i1, "flags", "discontinuedOperations"))

    def break_yoy(a, b):
        return is_num(a) and is_num(b) and b > 0 and (a / b > 2.5 or a / b < 0.4)
    structural = comparable and break_yoy(g(i0, "values", "revenue"), g(i1, "values", "revenue"))
    growth_block = ("Discontinued operations (e.g. a demerger) in the last two fiscal years: year-on-year figures are not like-for-like" if not comparable
                    else "Revenue changed by more than 2.5× / below 0.4× in one year (acquisition, demerger or restatement): year-on-year figures are not like-for-like" if structural else None)
    if growth_block:
        caveats.append(growth_block)
    growth_status = "not_comparable" if growth_block and dpp is not None else None
    E("profitability.operating_margin_change_pp", "profitability", "Operating margin change vs previous fiscal year (percentage points)", None if dpp is None else rnd(dpp, 2),
      unit="number", derived=True, formula="operatingMargin(latest FY) − operatingMargin(previous FY)",
      inputs={"latest": rnd(opm(i0), 2), "previous": rnd(opm(i1), 2)}, source="derived", asOf=g(i0, "periodEnd"), page="financials", status=growth_status, reason=growth_block or None)

    # ---- growth
    def growth(id, label, a, b, row, formula):
        v = ((a / b) - 1) * 100 if is_num(a) and is_num(b) and b > 0 else None
        blocked = bool(growth_block) and v is not None
        non_pos = is_num(b) and b <= 0 and is_num(a)
        E(id, "growth", label, None if blocked or non_pos else (None if v is None else rnd(v, 2)), unit="percent", derived=True, formula=formula,
          inputs={"latest": a, "previous": b}, source="derived", asOf=g(row, "periodEnd"), page="financials",
          status="not_comparable" if blocked else "not_meaningful" if non_pos else None,
          reason=growth_block if blocked else "Previous-year base is zero or negative, so a growth rate has no useful value" if non_pos else "Needs two comparable fiscal years of statements")
    growth("growth.revenue_yoy", "Revenue growth, latest fiscal year vs previous", g(i0, "values", "revenue"), g(i1, "values", "revenue"), i0, "(revenue FY / revenue previous FY − 1) × 100")
    growth("growth.net_income_yoy", "Net income growth, latest fiscal year vs previous", g(i0, "values", "netIncome"), g(i1, "values", "netIncome"), i0, "(net income FY / net income previous FY − 1) × 100")
    a, b = g(i0, "values", "revenue"), g(i3, "values", "revenue")
    v = (math.pow(a / b, 1 / 3) - 1) * 100 if is_num(a) and is_num(b) and b > 0 else None
    any_disc = bool(g(i0, "flags", "discontinuedOperations") or g(i1, "flags", "discontinuedOperations") or any(g(r, "flags", "discontinuedOperations") for r in income[:4]))
    blocked = any_disc and v is not None
    E("growth.revenue_cagr_3y", "growth", "Revenue CAGR over 3 fiscal years", None if blocked else (None if v is None else rnd(v, 2)), unit="percent", derived=True,
      formula="((revenue FY / revenue FY-3)^(1/3) − 1) × 100", inputs={"latest": a, "threeYearsAgo": b}, source="derived", asOf=g(i0, "periodEnd"), page="financials",
      status="not_comparable" if blocked else None, reason="Discontinued operations within the 3-year window" if blocked else "Needs four fiscal years of statements")
    E("growth.revenue_growth_ttm", "growth", "Revenue growth, latest quarter vs same quarter last year (provider)", times100(ks.get("revenueGrowth")), unit="percent",
      source="yahoo.financialData", asOf=fetched_at, page="key-statistics", note="Reported historical figure, not a forecast")
    E("growth.earnings_growth_yoy", "growth", "Earnings growth, latest quarter vs same quarter last year (provider)", times100(ks.get("earningsGrowth")), unit="percent",
      source="yahoo.financialData", asOf=fetched_at, page="key-statistics", note="Reported historical figure, not a forecast")

    # ---- leverage / liquidity
    b0 = balance[0] if balance else None

    def bank(reason):
        return {"status": "not_applicable", "reason": reason} if is_bank else {}
    debt, equity = g(b0, "values", "totalDebt"), g(b0, "values", "totalEquity")
    cash_amt = g(b0, "values", "cashAndShortTermInvestments")
    if cash_amt is None:
        cash_amt = g(b0, "values", "cashAndCashEquivalents")
    stmt("leverage.total_debt", "leverage", f"Total debt, {fy(b0)}", debt, b0, "currency", page="balance-sheet",
         **bank("Debt metrics are not comparable for banks and insurers (deposits and float are core business)"))
    net_debt = debt - cash_amt if is_num(debt) and is_num(cash_amt) else None
    E("leverage.net_debt", "leverage", f"Net debt (debt − cash), {fy(b0)}", net_debt, unit="currency", currency=fin_cur, derived=True, formula="totalDebt − cashAndShortTermInvestments",
      inputs={"totalDebt": debt, "cash": cash_amt}, source="derived", asOf=g(b0, "periodEnd"), page="balance-sheet", **bank("Not applicable for banks and insurers"))
    de = div(debt, equity)
    yahoo_de = ks["debtToEquity"] / 100 if is_num(ks.get("debtToEquity")) else None
    eq_pos = is_num(equity) and equity > 0
    de_val = rnd(de, 3) if de is not None and eq_pos else (None if de is not None else (None if yahoo_de is None else rnd(yahoo_de, 3)))
    de_extra = ({"status": "not_meaningful", "reason": "Total equity is zero or negative, so debt/equity has no useful value"} if de is not None and not eq_pos
                else bank("Not applicable for banks and insurers"))
    E("leverage.debt_to_equity", "leverage", "Debt / equity", de_val, unit="ratio", derived=de is not None or yahoo_de is not None,
      formula="totalDebt / totalEquity (latest fiscal year)" if de is not None else "Yahoo debtToEquity ÷ 100 (Yahoo reports a percentage)",
      inputs={"totalDebt": debt, "totalEquity": equity} if de is not None else {"yahooDebtToEquityPercent": ks.get("debtToEquity")},
      source="derived" if de is not None else "yahoo.financialData", asOf=g(b0, "periodEnd") if de is not None else fetched_at, page="balance-sheet", **de_extra)
    ebitda_fy = g(i0, "values", "ebitda")
    nde = net_debt / ebitda_fy if is_num(net_debt) and is_num(ebitda_fy) and ebitda_fy != 0 else None
    nde_extra = ({"status": "not_meaningful", "reason": "EBITDA is zero or negative, so the multiple has no useful value (this is itself a warning sign)", "rawValue": ebitda_fy}
                 if is_num(ebitda_fy) and ebitda_fy <= 0 and nde is not None else bank("EBITDA and net debt are not meaningful for banks and insurers"))
    E("leverage.net_debt_to_ebitda", "leverage", "Net debt / EBITDA", rnd(nde, 3) if nde is not None and is_num(ebitda_fy) and ebitda_fy > 0 else None, unit="ratio", derived=True,
      formula="netDebt / EBITDA (latest fiscal year, same currency)", inputs={"netDebt": net_debt, "ebitda": ebitda_fy}, source="derived", asOf=g(b0, "periodEnd"), page="balance-sheet",
      **{"reason": "Needs net debt and EBITDA for the latest fiscal year", **nde_extra})
    int_exp, op_inc = g(i0, "values", "interestExpense"), g(i0, "values", "operatingIncome")
    icov = op_inc / abs(int_exp) if is_num(op_inc) and is_num(int_exp) and abs(int_exp) > 0 else None
    E("leverage.interest_coverage", "leverage", "Interest coverage (operating income / interest expense)", None if icov is None else rnd(icov, 2), unit="ratio", derived=True,
      formula="operatingIncome / |interestExpense| (latest fiscal year)", inputs={"operatingIncome": op_inc, "interestExpense": int_exp}, source="derived", asOf=g(i0, "periodEnd"),
      page="financials", **{"reason": "Interest expense or operating income not provided", **bank("Not applicable for banks and insurers")})
    E("liquidity.current_ratio", "liquidity", "Current ratio", ks.get("currentRatio"), unit="ratio", source="yahoo.financialData", asOf=fetched_at, page="balance-sheet",
      **bank("Current ratio is not meaningful for banks and insurers"))
    E("liquidity.quick_ratio", "liquidity", "Quick ratio", ks.get("quickRatio"), unit="ratio", source="yahoo.financialData", asOf=fetched_at, page="balance-sheet",
      **bank("Not meaningful for banks and insurers"))
    stmt("liquidity.cash", "liquidity", f"Cash and short-term investments, {fy(b0)}", cash_amt, b0, "currency", page="balance-sheet")
    c2d = cash_amt / debt if is_num(cash_amt) and is_num(debt) and debt > 0 else None
    E("liquidity.cash_to_debt", "liquidity", "Cash / total debt", None if c2d is None else rnd(c2d, 3), unit="ratio", derived=True,
      formula="cashAndShortTermInvestments / totalDebt (latest fiscal year)", inputs={"cash": cash_amt, "totalDebt": debt}, source="derived", asOf=g(b0, "periodEnd"), page="balance-sheet",
      **{"reason": "The company reports no debt, so the ratio is undefined (see net debt)" if is_num(debt) and debt <= 0 else "Cash or debt not provided", **bank("Not applicable for banks and insurers")})

    # ---- cash flow
    c0 = cash[0] if cash else None
    ocf, capex = g(c0, "values", "operatingCashFlow"), g(c0, "values", "capitalExpenditure")
    fcf, fcf_meta = g(c0, "values", "freeCashFlow"), {}
    if not is_num(fcf) and is_num(ocf) and is_num(capex):
        fcf = ocf + capex
        fcf_meta = {"derived": True, "formula": "operatingCashFlow + capitalExpenditure (capex is reported as a negative number)", "inputs": {"operatingCashFlow": ocf, "capitalExpenditure": capex}}
    stmt("cashflow.operating_cf_fy", "cashflow", f"Operating cash flow, {fy(c0)}", ocf, c0, "currency", page="cash-flow")
    stmt("cashflow.capex_fy", "cashflow", f"Capital expenditure, {fy(c0)}", capex, c0, "currency", page="cash-flow")
    stmt("cashflow.fcf_fy", "cashflow", f"Free cash flow, {fy(c0)}", fcf, c0, "currency", page="cash-flow", **fcf_meta)
    rev0 = g(i0, "values", "revenue")
    fcfm = (fcf / rev0) * 100 if is_num(fcf) and is_num(rev0) and rev0 > 0 else None
    pa, pb = parse_ms(g(c0, "periodEnd")), parse_ms(g(i0, "periodEnd"))
    same_year = None if not (c0 and i0) else (pa is not None and pb is not None and abs(pa - pb) <= 5 * DAY)
    E("cashflow.fcf_margin", "cashflow", "Free cash flow margin (FCF / revenue)", rnd(fcfm, 2) if same_year and fcfm is not None else None, unit="percent", derived=True,
      formula="freeCashFlow / revenue × 100 (same fiscal year)", inputs={"freeCashFlow": fcf, "revenue": rev0}, source="derived", asOf=g(c0, "periodEnd"), page="cash-flow",
      reason="Cash-flow and income statements are for different fiscal years" if same_year is False else "Free cash flow or revenue not provided")
    ni0 = g(i0, "values", "netIncome")
    conv = ocf / ni0 if is_num(ocf) and is_num(ni0) and ni0 > 0 else None
    conv_extra = {"status": "not_meaningful", "reason": "Net income is zero or negative, so the ratio has no useful value", "rawValue": ni0} if is_num(ni0) and ni0 <= 0 else {}
    E("cashflow.cash_conversion", "cashflow", "Cash conversion (operating cash flow / net income)", rnd(conv, 3) if same_year and conv is not None else None, unit="ratio", derived=True,
      formula="operatingCashFlow / netIncome (same fiscal year)", inputs={"operatingCashFlow": ocf, "netIncome": ni0}, source="derived", asOf=g(c0, "periodEnd"), page="cash-flow",
      **{"reason": "Operating cash flow or net income not provided", **conv_extra})
    fcf_ttm, mcap = ks.get("freeCashFlow"), mv("marketCap")
    fy2 = (fcf_ttm / mcap) * 100 if is_num(fcf_ttm) and is_num(mcap) and mcap > 0 else None
    fy_extra = ({"status": "not_comparable", "reason": f"Statements are in {fin_cur or '?'} but the share price is in {price_cur or '?'}: not converted"}
                if fy2 is not None and not same_cur else {})
    E("valuation.fcf_yield", "valuation", "Free cash flow yield (TTM FCF / market cap)", rnd(fy2, 2) if same_cur and fy2 is not None else None, unit="percent", derived=True,
      formula="freeCashflow (TTM) / marketCap × 100", inputs={"freeCashflow": fcf_ttm, "marketCap": mcap}, source="derived", asOf=fetched_at, page="key-statistics",
      **{"reason": "Free cash flow or market cap not provided", **fy_extra})
    E("cashflow.fcf_ttm", "cashflow", "Free cash flow (TTM, provider)", fcf_ttm, unit="currency", currency=fin_cur, source="yahoo.financialData", asOf=fetched_at, page="key-statistics")

    # ---- dividends / ownership
    E("dividends.yield", "dividends", "Dividend yield", g(fun, "dividend", "dividendYield"), unit="percent", source="yahoo.summaryDetail", asOf=fetched_at, page="key-statistics",
      note="No value usually means the company pays no dividend")
    E("dividends.rate", "dividends", "Dividend per share (annual)", g(fun, "dividend", "dividendRate"), unit="currency", currency=price_cur, source="yahoo.summaryDetail", asOf=fetched_at, page="key-statistics")
    E("dividends.payout_ratio", "dividends", "Payout ratio", g(fun, "dividend", "payoutRatio"), unit="percent", source="yahoo.summaryDetail", asOf=fetched_at, page="key-statistics")
    E("ownership.insiders_pct", "ownership", "Held by insiders", g(fun, "ownership", "insiderOwnership"), unit="percent", source="yahoo.majorHoldersBreakdown", asOf=fetched_at, page="holders")
    E("ownership.institutions_pct", "ownership", "Held by institutions", g(fun, "ownership", "institutionalOwnership"), unit="percent", source="yahoo.majorHoldersBreakdown", asOf=fetched_at, page="holders")
    E("ownership.institutions_count", "ownership", "Number of institutions holding", g(fun, "ownership", "institutionsCount"), unit="count", source="yahoo.majorHoldersBreakdown", asOf=fetched_at, page="holders")

    # ---- momentum (descriptive history of the price, not a forecast)
    pts = [p for p in (g(inp, "chart", "points") or []) if is_num(p.get("c"))]
    closes = [p["c"] for p in pts]
    last = closes[-1] if closes else None
    last_t = pts[-1].get("t") if pts else None

    def sma(n):
        return seq_sum(closes[-n:]) / n if len(closes) >= n else None

    def ret_over(days):
        if not pts:
            return None
        target = parse_ms(last_t) - days * DAY
        idx = next((i for i, p in enumerate(pts) if (parse_ms(p["t"]) if parse_ms(p["t"]) is not None else float("nan")) >= target), -1)
        ok = idx > 0 or (idx == 0 and parse_ms(pts[0]["t"]) - target < 5 * DAY)
        base = pts[idx]["c"] if ok else None
        return {"r": (last / base - 1) * 100, "base": base, "baseT": pts[idx]["t"]} if base else None

    def mm(id, label, v, unit, **o):
        return E(id, "momentum", label, None if v is None else rnd(v, 2), **{"unit": unit, "currency": price_cur, "derived": True, "source": "derived", "asOf": last_t, "page": "chart", **o})
    r12, r6 = ret_over(365), ret_over(182)
    mm("momentum.return_12m", "Price return over the last 12 months (excl. dividends)", r12["r"] if r12 else None, "percent", formula="(last close / close 12 months earlier − 1) × 100",
       inputs={"lastClose": last, "closeThen": r12["base"] if r12 else None}, reason="Fewer than 12 months of daily prices available")
    mm("momentum.return_6m", "Price return over the last 6 months (excl. dividends)", r6["r"] if r6 else None, "percent", formula="(last close / close 6 months earlier − 1) × 100",
       inputs={"lastClose": last, "closeThen": r6["base"] if r6 else None}, reason="Fewer than 6 months of daily prices available")
    mm("momentum.sma50", "50-day average close", sma(50), "currency", formula="mean of the last 50 daily closes", inputs={"bars": min(50, len(closes))}, reason="Fewer than 50 daily bars")
    mm("momentum.sma200", "200-day average close", sma(200), "currency", formula="mean of the last 200 daily closes", inputs={"bars": min(200, len(closes))}, reason="Fewer than 200 daily bars")
    mm("momentum.price_vs_sma200_pct", "Price vs 200-day average", (last / sma(200) - 1) * 100 if sma(200) else None, "percent", formula="(last close / 200-day average − 1) × 100",
       inputs={"lastClose": last, "sma200": sma(200)}, reason="Fewer than 200 daily bars")
    mm("momentum.price_vs_sma50_pct", "Price vs 50-day average", (last / sma(50) - 1) * 100 if sma(50) else None, "percent", formula="(last close / 50-day average − 1) × 100",
       inputs={"lastClose": last, "sma50": sma(50)}, reason="Fewer than 50 daily bars")
    hi, px = mv("yearHigh"), mv("price")
    mm("momentum.pct_from_52w_high", "Price vs 52-week high", (px / hi - 1) * 100 if is_num(hi) and is_num(px) and hi > 0 else None, "percent", formula="(price / 52-week high − 1) × 100",
       inputs={"price": px, "yearHigh": hi}, asOf=as_of_stats, reason="Price or 52-week high not provided")

    # ---- news (third-party text; titles only, capped)
    usable = [n for n in (g(inp, "news", "data", "items") or []) if n.get("title") and not LISTING.search(n["title"])]
    news_items = [n for n in usable if not FORECAST.search(n["title"])]
    forecast_excluded = len(usable) - len(news_items)
    titles = [n["title"] for n in news_items[:15]]
    for i, n in enumerate(news_items[:8]):
        E(f"news.headline_{i + 1}", "news", f"Headline {i + 1} ({or_(n.get('publisher'), n.get('source'), 'unknown publisher')})", str(n.get("title") or "")[:200], unit="text",
          source=f"news:{n.get('source')}", sourceUrl=n.get("url"), asOf=n.get("publishedAt"), thirdParty=True, note="Third-party content; quoted, not verified")
    news_missing = g(inp, "news", "status") == "unavailable" or not inp.get("news")
    E("news.forecast_headlines_excluded", "news", "Headlines excluded because they quote third-party price targets or forecasts", None if news_missing else forecast_excluded, unit="count", derived=True,
      formula="count of headlines matching forecast / price-target phrases (src/evidence/tone.js)", inputs={"headlinesChecked": len(usable)}, source="derived", asOf=fetched_at, sourceUrl=url("news"))
    E("news.count", "news", "Recent headlines found", None if news_missing else len(news_items), unit="count", source="news", asOf=fetched_at, sourceUrl=url("news"))
    t = tone(titles)
    enough = t["counted"] >= 5
    E("news.tone", "news", "Headline tone score (−1 negative … +1 positive)", rnd(t["score"], 3) if enough else None, unit="number", derived=True,
      formula="(positive − negative headlines) / counted headlines; keyword lists in src/evidence/tone.js; headlines quoting price targets/forecasts are ignored",
      inputs={"positive": t["pos"], "negative": t["neg"], "neutral": t["neutral"], "ignoredForecasts": t["ignored"]}, source="derived", asOf=fetched_at, sourceUrl=url("news"),
      approximate=True, reason=f"Needs at least 5 usable headlines (have {t['counted']})", note="Crude keyword count, low weight")

    articles = [{"id": f"art{i + 1}", "title": str(n["title"])[:200], "url": n.get("url"), "publisher": or_(n.get("publisher"), n.get("source"), None), "source": n.get("source"),
                 "publishedAt": n.get("publishedAt") or None, "text": str(or_(n.get("text"), n.get("snippet"), ""))[:1800]} for i, n in enumerate(news_items[:10])]

    sections = summarize(items)
    return {
        "symbol": symbol, "generatedAt": fetched_at, "currency": price_cur, "financialCurrency": fin_cur, "isBank": is_bank, "caveats": caveats,
        "inputs": {"stats": g(inp, "stats", "status") or "missing", "about": g(inp, "about", "status") or "missing", "fundamentals": g(inp, "fundamentals", "status") or "missing",
                   "income": g(stm, "income", "status") or "missing", "balance": g(stm, "balance", "status") or "missing", "cashflow": g(stm, "cashflow", "status") or "missing",
                   "chart": "ok" if inp.get("chart") else "missing", "peers": g(inp, "peers", "status") or "missing", "news": g(inp, "news", "status") or "missing"},
        "items": items, "sections": sections, "articles": articles,
        "counts": {"total": len(items), "ok": len([i for i in items if i["status"] == "ok"]), "unavailable": len([i for i in items if i["status"] == "unavailable"]),
                   "other": len([i for i in items if i["status"] not in ("ok", "unavailable")])},
    }
