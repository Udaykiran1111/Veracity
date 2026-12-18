"""Pure mappers: raw Yahoo objects (normalised: {raw,fmt} flattened, dates -> datetime) -> normalized objects.
Rule: a missing / non-finite value is None ("Data unavailable"), NEVER 0. Zero is only returned when the source itself says 0.
Port of backend/src/providers/yahoo/mappers.js."""
import re
from datetime import datetime, UTC

from ...util import is_num, iso_ms


def num(v):
    return v if is_num(v) else None


def first(*vals):
    for v in vals:
        n = num(v)
        if n is not None:
            return n
    return None


def times(v, k):
    return None if num(v) is None else v * k


def absv(v):
    return None if num(v) is None else abs(v)


def s(v):
    return v.strip() if isinstance(v, str) and v.strip() else None


def _to_datetime(d):
    """Date-like -> aware datetime (UTC) or None. Numbers: seconds when < 1e12 else milliseconds (JS new Date(ms) for >= 1e12)."""
    if d is None or d == "" or d is False:
        return None
    if isinstance(d, datetime):
        return d if d.tzinfo else d.replace(tzinfo=UTC)
    if isinstance(d, (int, float)) and not isinstance(d, bool):
        try:
            return datetime.fromtimestamp((d / 1000) if d >= 1e12 else d, UTC)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(d, str):
        t = d.strip()
        try:
            dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            return None
    return None


def iso_date(d):
    t = _to_datetime(d)
    return None if t is None else t.date().isoformat()


def to_iso(d):
    t = _to_datetime(d)
    return None if t is None else iso_ms(t.timestamp() * 1000)


def map_exchange(price=None):
    price = price or {}
    ex = price.get("exchangeName") or price.get("exchange") or None
    if not ex:
        return None
    up = str(ex).upper()
    if "NASDAQ" in up or ex in ("NMS", "NGS", "NCM"):
        return "NASDAQ"
    if "NEW YORK STOCK EXCHANGE" in up or ex == "NYQ":
        return "NYSE"
    return ex


def map_income(item=None):
    item = item or {}
    date = iso_date(item.get("date"))
    year = date[:4] if date else None
    return {
        "date": date, "calendarYear": year, "fiscalYear": year,
        "revenue": first(item.get("totalRevenue"), item.get("operatingRevenue")),
        "costOfRevenue": first(item.get("costOfRevenue"), item.get("reconciledCostOfRevenue")),
        "grossProfit": num(item.get("grossProfit")),
        "researchAndDevelopmentExpenses": num(item.get("researchAndDevelopment")),
        "sellingGeneralAndAdministrativeExpenses": num(item.get("sellingGeneralAndAdministration")),
        "operatingIncome": num(item.get("operatingIncome")),
        "interestExpense": first(item.get("interestExpense"), item.get("interestExpenseNonOperating")),
        "netIncome": num(item.get("netIncome")),
        "netIncomeCommon": num(item.get("netIncomeCommonStockholders")),
        "netIncomeDiscontinued": num(item.get("netIncomeDiscontinuousOperations")),
        "normalizedEbitda": num(item.get("normalizedEBITDA")),
        "ebitdaReported": num(item.get("EBITDA")),
        "depreciationAndAmortization": first(item.get("reconciledDepreciation"), item.get("depreciationAndAmortizationInIncomeStatement")),
        "eps": first(item.get("dilutedEPS"), item.get("basicEPS")),
        "epsdiluted": first(item.get("dilutedEPS")),
    }


def map_balance(item=None):
    item = item or {}
    date = iso_date(item.get("date"))
    year = date[:4] if date else None
    eq = first(item.get("stockholdersEquity"), item.get("commonStockEquity"))
    return {
        "date": date, "calendarYear": year, "fiscalYear": year,
        "cashAndCashEquivalents": first(item.get("cashAndCashEquivalents"), item.get("cashEquivalents")),
        "cashAndShortTermInvestments": first(item.get("cashCashEquivalentsAndShortTermInvestments")),
        "netReceivables": first(item.get("accountsReceivable"), item.get("receivables")),
        "inventory": num(item.get("inventory")),
        "totalCurrentAssets": num(item.get("currentAssets")),
        "totalCurrentLiabilities": num(item.get("currentLiabilities")),
        "totalAssets": num(item.get("totalAssets")),
        "accountPayables": first(item.get("accountsPayable"), item.get("payables")),
        "shortTermDebt": num(item.get("currentDebt")),
        "longTermDebt": num(item.get("longTermDebt")),
        "totalLiabilities": num(item.get("totalLiabilitiesNetMinorityInterest")),
        "totalStockholdersEquity": eq, "totalEquity": eq,
        "totalDebt": num(item.get("totalDebt")),
        "ordinarySharesNumber": first(item.get("ordinarySharesNumber"), item.get("shareIssued")),
    }


def map_cash_flow(item=None):
    item = item or {}
    date = iso_date(item.get("date"))
    year = date[:4] if date else None
    ocf = num(item.get("operatingCashFlow"))
    return {
        "date": date, "calendarYear": year, "fiscalYear": year,
        "netCashProvidedByOperatingActivities": ocf, "operatingCashFlow": ocf,
        "capitalExpenditure": absv(item.get("capitalExpenditure")),
        "acquisitionsOperating": absv(item.get("netInvestmentPurchaseAndSale")),
        "repaymentOfDebt": absv(item.get("repaymentOfDebt")),
        "commonStockRepurchased": absv(first(item.get("commonStockPayments"), item.get("repurchaseOfCapitalStock"))),
        "dividendsPaid": absv(first(item.get("cashDividendsPaid"), item.get("commonStockDividendPaid"))),
        "freeCashFlow": num(item.get("freeCashFlow")),
        "depreciationAndAmortization": first(item.get("depreciationAndAmortization"), item.get("depreciationAmortizationDepletion")),
    }


def map_key_statistics(raw=None):
    raw = raw or {}
    sd, st, f = raw.get("summaryDetail") or {}, raw.get("defaultKeyStatistics") or {}, raw.get("financialData") or {}
    return {
        "evToRevenue": num(st.get("enterpriseToRevenue")), "evToEbitda": num(st.get("enterpriseToEbitda")),
        "peTrailing": num(sd.get("trailingPE")), "peForward": first(sd.get("forwardPE"), st.get("forwardPE")), "pegRatio": num(st.get("pegRatio")),
        "priceToSales": first(sd.get("priceToSalesTrailing12Months"), st.get("priceToSalesTrailing12Months")),
        "priceToBook": first(st.get("priceToBook"), sd.get("priceToBook")), "bookValue": num(st.get("bookValue")),
        "grossMargin": num(f.get("grossMargins")), "operatingMargin": num(f.get("operatingMargins")), "ebitdaMargin": num(f.get("ebitdaMargins")),
        "profitMargin": num(f.get("profitMargins")), "roe": num(f.get("returnOnEquity")), "roa": num(f.get("returnOnAssets")),
        "revenueGrowth": num(f.get("revenueGrowth")), "earningsGrowth": num(f.get("earningsGrowth")),
        "revenue": num(f.get("totalRevenue")), "grossProfit": num(f.get("grossProfits")), "ebitda": num(f.get("ebitda")),
        "netIncomeToCommon": num(st.get("netIncomeToCommon")), "trailingEps": num(st.get("trailingEps")), "forwardEps": num(st.get("forwardEps")),
        "cash": num(f.get("totalCash")), "cashPerShare": num(f.get("totalCashPerShare")), "freeCashFlow": num(f.get("freeCashflow")),
        "operatingCashFlow": num(f.get("operatingCashflow")), "totalDebt": num(f.get("totalDebt")), "debtToEquity": num(f.get("debtToEquity")),
        "currentRatio": num(f.get("currentRatio")), "quickRatio": num(f.get("quickRatio")), "beta": num(sd.get("beta")),
    }


def map_ownership(raw=None):
    raw = raw or {}
    mh = raw.get("majorHoldersBreakdown") or {}
    it = raw.get("insiderTransactions")
    tx = it if isinstance(it, list) else (it or {}).get("transactions") or []
    return {
        "insiderOwnership": times(mh.get("insidersPercentHeld"), 100), "institutionalOwnership": times(mh.get("institutionsPercentHeld"), 100),
        "floatOwnership": times(mh.get("institutionsFloatPercentHeld"), 100), "institutionsCount": num(mh.get("institutionsCount")),
        "insiderTransactions": [{"insider": s(t.get("filerName")), "position": s(t.get("filerRelation")), "transactionText": s(t.get("transactionText")),
                                 "shares": num(t.get("shares")), "value": num(t.get("value")), "date": iso_date(t.get("startDate"))} for t in tx],
    }


def map_dividend(raw=None):
    sd = (raw or {}).get("summaryDetail") or {}
    return {"dividendYield": times(sd.get("dividendYield"), 100), "dividendRate": num(sd.get("dividendRate")),
            "payoutRatio": times(sd.get("payoutRatio"), 100), "exDividendDate": iso_date(sd.get("exDividendDate"))}


def map_market_quote(q=None):
    q = q or {}
    return {
        "symbol": s(q.get("symbol")), "name": s(q.get("shortName")) or s(q.get("longName")), "currency": s(q.get("currency")),
        "exchange": s(q.get("fullExchangeName")), "exchangeCode": s(q.get("exchange")), "quoteType": s(q.get("quoteType")),
        "price": num(q.get("regularMarketPrice")), "change": num(q.get("regularMarketChange")), "changePercent": num(q.get("regularMarketChangePercent")),
        "volume": num(q.get("regularMarketVolume")), "previousClose": num(q.get("regularMarketPreviousClose")), "open": num(q.get("regularMarketOpen")),
        "dayHigh": num(q.get("regularMarketDayHigh")), "dayLow": num(q.get("regularMarketDayLow")),
        "yearHigh": num(q.get("fiftyTwoWeekHigh")), "yearLow": num(q.get("fiftyTwoWeekLow")), "marketCap": num(q.get("marketCap")),
        "pe": num(q.get("trailingPE")), "eps": num(q.get("epsTrailingTwelveMonths")), "averageVolume": num(q.get("averageDailyVolume3Month")),
        "marketState": s(q.get("marketState")), "delayMinutes": num(q.get("exchangeDataDelayedBy")), "quoteTime": to_iso(q.get("regularMarketTime")),
        "timezone": s(q.get("exchangeTimezoneName")), "timezoneShort": s(q.get("exchangeTimezoneShortName")),
        "preMarketPrice": num(q.get("preMarketPrice")), "postMarketPrice": num(q.get("postMarketPrice")),
    }


def map_news_item(n=None):
    n = n or {}
    thumbs = (n.get("thumbnail") or {}).get("resolutions") or []
    return {"id": s(n.get("uuid")), "title": s(n.get("title")), "publisher": s(n.get("publisher")), "url": s(n.get("link")),
            "publishedAt": to_iso(n.get("providerPublishTime")), "thumbnail": s(thumbs[0].get("url")) if thumbs else None,
            "relatedTickers": n["relatedTickers"] if isinstance(n.get("relatedTickers"), list) else []}


def map_ratios(fin=None):
    fin = fin or {}
    return {"grossProfitMargin": num(fin.get("grossMargins")), "operatingProfitMargin": num(fin.get("operatingMargins")), "profitMargin": num(fin.get("profitMargins")),
            "currentRatio": num(fin.get("currentRatio")), "quickRatio": num(fin.get("quickRatio")), "debtToEquity": num(fin.get("debtToEquity")),
            "returnOnEquity": num(fin.get("returnOnEquity")), "returnOnAssets": num(fin.get("returnOnAssets"))}


def map_key_metrics(raw=None):
    raw = raw or {}
    f, sd, p = raw.get("financialData") or {}, raw.get("summaryDetail") or {}, raw.get("price") or {}
    return {"returnOnEquity": num(f.get("returnOnEquity")), "returnOnAssets": num(f.get("returnOnAssets")), "marketCap": first(p.get("marketCap"), sd.get("marketCap"))}


def map_quote(sym, raw=None):
    raw = raw or {}
    p, sd, st = raw.get("price") or {}, raw.get("summaryDetail") or {}, raw.get("defaultKeyStatistics") or {}
    qt = p.get("regularMarketTime")
    return {"symbol": str(sym).upper(), "name": s(p.get("shortName")) or s(p.get("longName")) or None, "currency": s(p.get("currency")), "exchange": map_exchange(p),
            "price": first(p.get("regularMarketPrice"), sd.get("regularMarketPrice")),
            "changesPercentage": times(first(p.get("regularMarketChangePercent"), sd.get("regularMarketChangePercent")), 100),
            "change": first(p.get("regularMarketChange"), sd.get("regularMarketChange")),
            "dayLow": first(p.get("regularMarketDayLow"), sd.get("dayLow")), "dayHigh": first(p.get("regularMarketDayHigh"), sd.get("dayHigh")),
            "yearHigh": num(sd.get("fiftyTwoWeekHigh")), "yearLow": num(sd.get("fiftyTwoWeekLow")), "marketCap": first(p.get("marketCap"), sd.get("marketCap")),
            "volume": first(p.get("regularMarketVolume"), sd.get("volume")), "open": first(p.get("regularMarketOpen"), sd.get("open")),
            "previousClose": first(p.get("regularMarketPreviousClose"), sd.get("previousClose")), "eps": num(st.get("trailingEps")), "pe": num(sd.get("trailingPE")),
            "marketState": s(p.get("marketState")), "quoteTime": to_iso(qt) if iso_date(qt) else None}


def map_profile(symbol, raw=None):
    raw = raw or {}
    asset, sd, p = raw.get("assetProfile") or {}, raw.get("summaryDetail") or {}, raw.get("price") or {}
    ceo = next((o for o in asset.get("companyOfficers") or [] if re.search(r"chief executive officer|\bceo\b", o.get("title") or "", re.I)), None)
    address = ", ".join(str(x) for x in [asset.get("address1"), asset.get("city"), asset.get("state"), asset.get("country")] if x)
    return {"symbol": str(symbol).upper(), "companyName": s(p.get("shortName")) or s(p.get("longName")), "description": s(asset.get("longBusinessSummary")),
            "ceo": s(ceo.get("name")) if ceo else None, "sector": s(asset.get("sector")), "industry": s(asset.get("industry")), "website": s(asset.get("website")),
            "country": s(asset.get("country")), "exchange": s(p.get("exchangeName")), "exchangeShortName": map_exchange(p), "currency": s(p.get("currency")),
            "price": first(p.get("regularMarketPrice"), sd.get("regularMarketPrice")), "beta": num(sd.get("beta")), "marketCap": first(p.get("marketCap"), sd.get("marketCap")),
            "image": None, "quoteType": s(p.get("quoteType")), "changes": first(p.get("regularMarketChange"), sd.get("regularMarketChange")),
            "changePercentage": times(first(p.get("regularMarketChangePercent"), sd.get("regularMarketChangePercent")), 100), "phone": s(asset.get("phone")), "address": address or None}


def map_analyst(raw=None):
    raw = raw or {}
    f = raw.get("financialData") or {}
    trend = (raw.get("recommendationTrend") or {}).get("trend") or []
    return {"recommendationMean": num(f.get("recommendationMean")), "recommendationKey": s(f.get("recommendationKey")), "numberOfAnalysts": num(f.get("numberOfAnalystOpinions")),
            "targetHighPrice": num(f.get("targetHighPrice")), "targetLowPrice": num(f.get("targetLowPrice")), "targetMeanPrice": num(f.get("targetMeanPrice")),
            "targetMedianPrice": num(f.get("targetMedianPrice")),
            "trends": [{"period": s(t.get("period")), "strongBuy": num(t.get("strongBuy")), "buy": num(t.get("buy")), "hold": num(t.get("hold")), "sell": num(t.get("sell")), "strongSell": num(t.get("strongSell"))} for t in trend]}


_ = re
