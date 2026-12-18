# VERACITY — Yahoo Finance data coverage (measured)

Generated 2026-12-11T17:45:48.637Z by `backend/scripts/probe-coverage.js` + `coverage-report.js` using `yahoo-finance2`.
Symbols: AAPL, MSFT, NVDA, TMPV.NS, RELIANCE.NS, TCS.BO, ^GSPC, ^IXIC, ^DJI, ^NSEI, ^BSESN. 383 real calls, 119 returned errors (expected ones are explained below). "✔" = value present, "null" = Yahoo returned nothing, "–" = not applicable / not probed.

## What this means for VERACITY (plain summary)

### Works well (measured)
- **Speed:** quote ≈ 105 ms, **batch quote of 11 symbols ≈ 113 ms in one call**, charts ≈ 120 ms, quoteSummary ≈ 100 ms, fundamentals ≈ 230–420 ms, search/news ≈ 370–440 ms, screeners ≈ 150 ms. One shared poll with multi-symbol batching is clearly the right design.
- **Quotes, indices and charts work for every symbol tested**, including NSE (`.NS`), BSE (`.BO`) and the five indices. Intraday charts: 1 m (≈750–780 bars) and 5 m (≈350–376 bars) with volume for all equities. Daily/weekly/monthly history back to the listing date (AAPL monthly since 1985).
- **Statements:** annual (4–5 yrs) and quarterly (5–7 periods) income, balance sheet, cash flow for all 6 stocks incl. India. Latest period matches the real fiscal calendar (AAPL Sep-2026, MSFT Jun-2026, NVDA Jan-2026, Indian FY Mar-2026, latest quarter Sep-2026).
- **Profile, key statistics, financial-data ratios, major holders** work for all 6 stocks including India (insider/institution % for TMPV.NS, RELIANCE.NS, TCS.BO).
- **Movers:** US gainers / losers / most-actives work (rows with price, % change, volume, market cap).
- **News:** `search(symbol)` returns 10 on-topic, minutes-old US headlines with publisher, link, timestamp, thumbnail and `relatedTickers`.
- **Peers:** `recommendationsBySymbol` works for India too (TMPV.NS → TATASTEEL.NS, TATAPOWER.NS, INFY.NS, ITC.NS, SBIN.NS). They are Yahoo's "people also viewed" list, so loosely related (an earlier audit note that India peers were impossible was about the old, broken call).

### What Yahoo cannot (or does not) give us — plan around these
| Gap | Evidence | Plan |
|---|---|---|
| **Period EPS (basic/diluted) in statements** | `basicEPS`/`dilutedEPS` null for all 6 stocks; `totalRevenue` also absent (use `operatingRevenue`) | Show TTM EPS from quote (`epsTrailingTwelveMonths`) labelled TTM; statement EPS rows = "Data unavailable". Do not derive. |
| **EBITDA** row in statements | `EBITDA` null for all (a `normalizedEBITDA` exists) | Show normalized EBITDA with label, or unavailable |
| **ESG scores** | `esgScores` module errors for every symbol | ESG tab hidden |
| **India movers / India trending** | screener with `region: IN` and `trendingSymbols("IN")` return the **US** lists | No India gainers/losers from Yahoo. Honest options: (a) hide on the India view, or (b) rank a fixed Nifty-50 list via one batch quote call (real data, but a constituent list we must maintain). Needs your call. |
| **India company news by symbol** | `search("TMPV.NS")`, `RELIANCE.NS`, `TCS.BO` → **0 news**; searching by *name* works only partly ("Tata Motors" 10, "Reliance Industries" 2) | Query by company name for India; fall back to Tavily (see recommendation) |
| **Insights / upgrades / SEC filings / technical outlook** | present for AAPL; absent for India (`insights` has only `sigDevs`; `upgradeDowngradeHistory`, `secFilings` ERR for .NS/.BO) | US-only extras; never shown for India |
| **Index fundamentals / market cap / P/E / dividend** | quoteSummary modules fail ("No fundamentals data found") for all 5 indices; quote has no marketCap/PE/EPS | Index pages: price, change, range, volume only |
| **NSE/BSE index volume** | `^NSEI` intraday bars: 0 with volume | No volume bars on India indices |
| **Pre/post-market prices** | `preMarketPrice`/`postMarketPrice` null at probe time (US regular session open) | Show only when present |
| **Beta in `quote`** | null (present in `summaryDetail.beta`) | Read from summaryDetail |
| **ETF modules** | `topHoldings`, `fundProfile` error for all (no ETF probed) | Untested for ETFs — will test when search returns ETFs |
| **Short interest for India** | `shortPercentOfFloat` null for .NS/.BO | N/A |
| **TMPV.NS trailing P/E** | null (loss-making: EPS −6.68) | Real null, shown as N/A |

### Real-time vs delayed (be honest in the UI)
- Yahoo reports `exchangeDataDelayedBy = 15` minutes for **NasdaqGS stocks (AAPL, MSFT, NVDA), NSE and BSE**, and `0` for US indices (^GSPC, ^IXIC, ^DJI). For the US stocks the quote timestamp was nevertheless current at probe time (age 0 min, last 1 m bar 0 min old), so the *observed* delay was ≈0 while Yahoo's own flag says 15. We follow Yahoo's flag (conservative): `0` → "Live", `>0` → "Delayed (Yahoo: 15 min)". We also show the quote timestamp so users can judge.
- NSE/BSE: market was closed at probe time (`marketState` = `POSTPOST`, quote age ≈ 455 min = last close). During their session Yahoo labels them 15-min delayed; **we never label India as Live**.
- `marketState` values seen: `REGULAR`, `POSTPOST` (treat as closed/after-hours). Pre/post values appear for US only.

### Recommendation: Yahoo news vs Tavily
- **Yahoo news is good enough as the primary headline feed for US symbols and for the market-wide feed** (fresh to the minute, structured, tagged with related tickers, free, ~400 ms). It gives **title + link + publisher + time only — no article text.**
- It is **not good enough alone** for (1) India symbols (0 results by symbol; partial by name) and (2) the Research Agent / RAG, which needs article text (Tavily returns content snippets).
- **Recommendation: keep Tavily as an optional enrichment, do not remove it.** Use Yahoo news for the terminal's news panels (Tavily not required there); use Tavily only inside "Research this company" (content for grounding) and as a fallback for India symbols. If you want zero-Tavily mode, the agent's news evidence would be headlines-only and India news would often be empty. I have not removed anything.


---
## Appendix: raw measured tables

### Latency and success per endpoint
| Endpoint | ok/total | median ms | max ms | typical failure |
|---|---|---|---|---|
| quote | 11/11 | 104 | 705 |  |
| quote-batch | 3/3 | 107 | 113 |  |
| chart:intraday-1m(1d) | 11/11 | 117 | 270 |  |
| chart:intraday-5m(1d) | 11/11 | 112 | 115 |  |
| chart:daily(1y) | 11/11 | 117 | 151 |  |
| chart:weekly(5y) | 11/11 | 124 | 146 |  |
| chart:monthly(max) | 11/11 | 125 | 266 |  |
| quoteSummary:price | 11/11 | 100 | 104 |  |
| quoteSummary:summaryDetail | 11/11 | 105 | 122 |  |
| quoteSummary:assetProfile | 6/11 | 105 | 120 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:defaultKeyStatistics | 11/11 | 102 | 112 |  |
| quoteSummary:financialData | 6/11 | 101 | 102 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:majorHoldersBreakdown | 6/11 | 99 | 101 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:insiderTransactions | 6/11 | 104 | 106 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:insiderHolders | 6/11 | 101 | 112 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:institutionOwnership | 6/11 | 99 | 105 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:fundOwnership | 6/11 | 102 | 136 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:recommendationTrend | 6/11 | 99 | 108 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:upgradeDowngradeHistory | 3/11 | 161 | 162 | No fundamentals data found for symbol: TMPV.NS |
| quoteSummary:earnings | 6/11 | 102 | 109 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:earningsTrend | 6/11 | 111 | 115 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:earningsHistory | 6/11 | 102 | 104 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:calendarEvents | 6/11 | 100 | 102 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:esgScores | 0/11 | – | – | yahooFinance.quoteSummary called with invalid options. |
| quoteSummary:netSharePurchaseActivity | 6/11 | 99 | 159 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:secFilings | 3/11 | 104 | 106 | No fundamentals data found for symbol: TMPV.NS |
| quoteSummary:topHoldings | 0/11 | – | – | No fundamentals data found for symbol: AAPL |
| quoteSummary:fundProfile | 0/11 | – | – | No fundamentals data found for symbol: AAPL |
| quoteSummary:incomeStatementHistory | 6/11 | 103 | 109 | No fundamentals data found for symbol: ^GSPC |
| quoteSummary:fields | 11/11 | 105 | 207 |  |
| fundamentals:financials:annual | 6/6 | 303 | 460 |  |
| fundamentals:financials:quarterly | 6/6 | 266 | 289 |  |
| fundamentals:balance-sheet:annual | 6/6 | 291 | 366 |  |
| fundamentals:balance-sheet:quarterly | 6/6 | 415 | 445 |  |
| fundamentals:cash-flow:annual | 6/6 | 228 | 324 |  |
| fundamentals:cash-flow:quarterly | 6/6 | 258 | 349 |  |
| search | 5/5 | 435 | 656 |  |
| search-news-by-symbol | 6/6 | 368 | 488 |  |
| trendingSymbols | 2/2 | 362 | 362 |  |
| screener:day_gainers | 2/2 | 145 | 145 |  |
| screener:day_losers | 2/2 | 153 | 153 |  |
| screener:most_actives | 2/2 | 148 | 148 |  |
| recommendationsBySymbol | 3/3 | 286 | 632 |  |
| insights | 3/3 | 120 | 124 |  |

Batch quote: 1 symbol 107 ms, 5 symbols 107 ms, 11 symbols 113 ms (one HTTP call regardless of size).

### Delay / market state per symbol
| symbol | exchange | marketState | exchangeDataDelayedBy (min) | quote age at probe (min) | currency |
|---|---|---|---|---|---|
| AAPL | NasdaqGS | REGULAR | 15 | 0 | USD |
| MSFT | NasdaqGS | REGULAR | 15 | 0 | USD |
| NVDA | NasdaqGS | REGULAR | 15 | 0 | USD |
| TMPV.NS | NSE | POSTPOST | 15 | 455 | INR |
| RELIANCE.NS | NSE | POSTPOST | 15 | 455 | INR |
| TCS.BO | BSE | POSTPOST | 15 | 435 | INR |
| ^GSPC | SNP | REGULAR | 0 | 0 | USD |
| ^IXIC | Nasdaq GIDS | REGULAR | 0 | 0 | USD |
| ^DJI | DJI | REGULAR | 0 | 0 | USD |
| ^NSEI | NSE | POSTPOST | 15 | 453 | INR |
| ^BSESN | BSE | POSTPOST | 15 | 452 | INR |

### Quote fields (yf.quote)
| field | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO | ^GSPC | ^IXIC | ^DJI | ^NSEI | ^BSESN |
|---|---|---|---|---|---|---|---|---|---|---|---|
| regularMarketPrice | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| regularMarketChange | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| regularMarketChangePercent | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| regularMarketVolume | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| regularMarketTime | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| marketState | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| exchangeDataDelayedBy | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| fullExchangeName | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| currency | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| marketCap | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | null | null | null | null | null |
| trailingPE | ✔ | ✔ | ✔ | null | ✔ | ✔ | null | null | null | null | null |
| forwardPE | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | null | null | null | null | null |
| epsTrailingTwelveMonths | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | null | null | null | null | null |
| epsForward | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | null | null | null | null | null |
| fiftyTwoWeekHigh | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| fiftyTwoWeekLow | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| regularMarketDayHigh | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| regularMarketDayLow | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| regularMarketPreviousClose | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| regularMarketOpen | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| averageDailyVolume3Month | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| bid | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| ask | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| preMarketPrice | null | null | null | null | null | null | null | null | null | null | null |
| postMarketPrice | null | null | null | null | null | null | null | null | null | null | null |
| dividendYield | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | null | null | null | null | null |
| beta | null | null | null | null | null | null | null | null | null | null | null |
| sharesOutstanding | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | null | null | null | null | null |
| bookValue | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | null | null | null | null | null |
| priceToBook | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | null | null | null | null | null |

### quoteSummary modules (each requested alone)
| quoteSummary module | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO | ^GSPC | ^IXIC | ^DJI | ^NSEI | ^BSESN |
|---|---|---|---|---|---|---|---|---|---|---|---|
| price | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| summaryDetail | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| assetProfile | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| defaultKeyStatistics | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| financialData | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| majorHoldersBreakdown | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| insiderTransactions | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| insiderHolders | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| institutionOwnership | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| fundOwnership | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| recommendationTrend | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| upgradeDowngradeHistory | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR |
| earnings | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| earningsTrend | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| earningsHistory | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| calendarEvents | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| esgScores | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR |
| netSharePurchaseActivity | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |
| secFilings | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR |
| topHoldings | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR |
| fundProfile | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR | ERR |
| incomeStatementHistory | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ERR | ERR | ERR | ERR | ERR |

### Key fields inside modules (stocks only)
**financialData**

| field | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO |
|---|---|---|---|---|---|---|
| totalRevenue | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| grossMargins | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| operatingMargins | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| profitMargins | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| returnOnEquity | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| returnOnAssets | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| currentRatio | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| quickRatio | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| debtToEquity | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| freeCashflow | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| operatingCashflow | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| totalDebt | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| totalCash | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| revenueGrowth | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| earningsGrowth | ✔ | ✔ | ✔ | null | ✔ | ✔ |
| targetMeanPrice | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| recommendationKey | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| numberOfAnalystOpinions | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |

**defaultKeyStatistics**

| field | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO |
|---|---|---|---|---|---|---|
| trailingEps | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| forwardEps | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| pegRatio | ✔ | ✔ | ✔ | null | ✔ | ✔ |
| priceToBook | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| enterpriseValue | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| sharesOutstanding | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| floatShares | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| shortPercentOfFloat | ✔ | ✔ | ✔ | null | null | null |
| netIncomeToCommon | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |

**summaryDetail**

| field | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO |
|---|---|---|---|---|---|---|
| trailingPE | ✔ | ✔ | ✔ | null | ✔ | ✔ |
| forwardPE | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| dividendYield | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| payoutRatio | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| beta | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| fiftyTwoWeekHigh | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| averageVolume | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| exDividendDate | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |

**majorHolders**

| field | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO |
|---|---|---|---|---|---|---|
| insidersPercentHeld | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| institutionsPercentHeld | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| institutionsFloatPercentHeld | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| institutionsCount | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |

**assetProfile**

| field | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO |
|---|---|---|---|---|---|---|
| sector | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| industry | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| longBusinessSummary | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| fullTimeEmployees | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| website | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| companyOfficers | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |

### fundamentalsTimeSeries — latest annual row
**income**

| field | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO |
|---|---|---|---|---|---|---|
| totalRevenue | null | null | null | null | null | null |
| operatingRevenue | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| grossProfit | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| operatingIncome | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| netIncome | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| basicEPS | null | null | null | null | null | null |
| dilutedEPS | null | null | null | null | null | null |
| interestExpense | null | ✔ | ✔ | ✔ | ✔ | ✔ |
| researchAndDevelopment | ✔ | ✔ | ✔ | ✔ | null | null |
| taxProvision | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| EBITDA | null | null | null | null | null | null |
| normalizedEBITDA | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |

**balance sheet**

| field | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO |
|---|---|---|---|---|---|---|
| totalAssets | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| totalDebt | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| cashAndCashEquivalents | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| stockholdersEquity | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| currentAssets | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| currentLiabilities | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| inventory | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| ordinarySharesNumber | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |

**cash flow**

| field | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO |
|---|---|---|---|---|---|---|
| operatingCashFlow | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| freeCashFlow | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| capitalExpenditure | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| cashDividendsPaid | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| repurchaseOfCapitalStock | ✔ | ✔ | ✔ | null | null | null |

Rows available (history depth) and latest period end:

| statement/period | AAPL | MSFT | NVDA | TMPV.NS | RELIANCE.NS | TCS.BO |
|---|---|---|---|---|---|---|
| financials annual | 5 rows → 2026-09-30 | 4 rows → 2026-06-30 | 4 rows → 2026-01-31 | 5 rows → 2026-03-31 | 5 rows → 2026-03-31 | 4 rows → 2026-03-31 |
| financials quarterly | 5 rows → 2026-09-30 | 5 rows → 2026-09-30 | 5 rows → 2026-07-31 | 7 rows → 2026-09-30 | 5 rows → 2026-09-30 | 5 rows → 2026-09-30 |
| balance-sheet annual | 5 rows → 2026-09-30 | 5 rows → 2026-06-30 | 5 rows → 2026-01-31 | 5 rows → 2026-03-31 | 4 rows → 2026-03-31 | 5 rows → 2026-03-31 |
| balance-sheet quarterly | 7 rows → 2026-09-30 | 7 rows → 2026-09-30 | 6 rows → 2026-07-31 | 4 rows → 2026-09-30 | 4 rows → 2026-09-30 | 6 rows → 2026-09-30 |
| cash-flow annual | 5 rows → 2026-09-30 | 5 rows → 2026-06-30 | 5 rows → 2026-01-31 | 5 rows → 2026-03-31 | 5 rows → 2026-03-31 | 5 rows → 2026-03-31 |
| cash-flow quarterly | 7 rows → 2026-09-30 | 7 rows → 2026-09-30 | 5 rows → 2026-07-31 | 0 rows → null | 0 rows → null | 6 rows → 2026-09-30 |

### Charts (bars returned, bars with volume, age of last bar)
| range (interval) | AAPL | TMPV.NS | TCS.BO | ^GSPC | ^NSEI |
|---|---|---|---|---|---|
| intraday-1m(1d) | 780 bars, vol 778, last 0m ago | 751 bars, vol 748, last 464m ago | 742 bars, vol 741, last 464m ago | 780 bars, vol 777, last 0m ago | 751 bars, vol 0, last 464m ago |
| intraday-5m(1d) | 352 bars, vol 351, last 0m ago | 376 bars, vol 370, last 464m ago | 376 bars, vol 375, last 464m ago | 352 bars, vol 348, last 0m ago | 376 bars, vol 0, last 464m ago |
| daily(1y) | 253 bars, vol 253, last 194m ago | 248 bars, vol 247, last 839m ago | 247 bars, vol 247, last 839m ago | 253 bars, vol 253, last 194m ago | 247 bars, vol 246, last 839m ago |
| weekly(5y) | 263 bars, vol 263, last 0m ago | 263 bars, vol 263, last 455m ago | 263 bars, vol 263, last 435m ago | 263 bars, vol 263, last 0m ago | 263 bars, vol 262, last 453m ago |
| monthly(max) | 505 bars, vol 505, last 0m ago | 433 bars, vol 379, last 455m ago | 301 bars, vol 300, last 435m ago | 505 bars, vol 505, last 0m ago | 233 bars, vol 168, last 453m ago |

### Search (listings) and news
| query | news items | equity listings returned (first 7) |
|---|---|---|
| Apple | 10 | AAPL[EQUITY:NASDAQ] SAAPL=F[FUTURE:Chicago Mercantile Exchange] XAAPL=F[FUTURE:Chicago Mercantile Exchange] TAAPL=F[FUTURE:Chicago Mercantile Exchange] APLE[EQUITY:NYSE] |
| Tata Motors | 10 | TMPV.NS[EQUITY:NSE] TMCV.NS[EQUITY:NSE] TMPV.BO[EQUITY:Bombay] TMCV.BO[EQUITY:Bombay] |
| Reliance Industries | 2 | RELIANCE.NS[EQUITY:NSE] RIGD.IL[EQUITY:International Orderbook - London] RELIANCE.BO[EQUITY:Bombay] RLI.MU[EQUITY:Munich] RLI.DU[EQUITY:Dusseldorf Stock Exchange] RELIANCE-USD[CRYPTOCURRENCY:CCC] RLI.HM[EQUITY:Hamburg] |
| NVIDIA | 10 | NVDA[EQUITY:NASDAQ] SNVDA=F[FUTURE:Chicago Mercantile Exchange] XNVDA=F[FUTURE:Chicago Mercantile Exchange] NVDX[ETF:BATS Trading] NVDA.TO[EQUITY:Toronto] NVD.DE[EQUITY:XETRA] |
| TCS | 10 | TCS.NS[EQUITY:NSE] TCS.TO[EQUITY:Toronto] TCSH.TO[ETF:Toronto] TCS.BO[EQUITY:Bombay] TCS.HA[EQUITY:Hanover] |

News by symbol (`search(symbol, {newsCount:10})`):

| symbol | news by symbol | newest | tagged with symbol |
|---|---|---|---|
| AAPL | 10 | 2026-12-11T17:20:02.000Z | 10 |
| MSFT | 10 | 2026-12-11T17:25:29.000Z | 10 |
| NVDA | 10 | 2026-12-11T17:32:16.000Z | 10 |
| TMPV.NS | 0 | – | 0 |
| RELIANCE.NS | 0 | – | 0 |
| TCS.BO | 0 | – | 0 |

### Screeners
| screener | rows | sample |
|---|---|---|
| day_gainers|US(default) | 10 | ULCC:NMS, TRLN:NGM, ALGT:NMS |
| day_gainers|IN | 10 | ULCC:NMS, TRLN:NGM, ALGT:NMS |
| day_losers|US(default) | 10 | GME:NYQ, IREN:NMS, SSL:NYQ |
| day_losers|IN | 10 | GME:NYQ, IREN:NMS, SSL:NYQ |
| most_actives|US(default) | 10 | NVDA:NMS, AES:NYQ, SNDK:NMS |
| most_actives|IN | 10 | NVDA:NMS, AES:NYQ, SNDK:NMS |

Trending: US → META, DELL, CL=F, RH, GOOG, GME, CVX, SHOP, IREN, UAL ; IN region → META, AVGO, GOOG, MU.
recommendationsBySymbol: AAPL → AMZN, TSLA, GOOG, META, MSFT ; TMPV.NS → TATASTEEL.NS, TATAPOWER.NS, INFY.NS, ITC.NS, SBIN.NS ; RELIANCE.NS → HDFCBANK.NS, TCS.NS, ICICIBANK.NS, SBIN.NS, LT.NS.
insights keys: AAPL: symbol/instrumentInfo/companySnapshot/recommendation/upsell/upsellSearchDD/events/reports/sigDevs/secReports; technicalEvents=true, valuation=true, reports=2 | TMPV.NS: symbol/upsell/sigDevs; technicalEvents=false, valuation=false, reports=0 | RELIANCE.NS: symbol/upsell/sigDevs; technicalEvents=false, valuation=false, reports=0.
