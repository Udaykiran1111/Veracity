# Yahoo gap workarounds — measured

Generated 2026-12-11T18:24:14.967Z by `backend/scripts/probe-gaps.js` (+ `gaps-report.js`). All values are real Yahoo responses; "null" = Yahoo returned nothing; "ERR" = call failed. Latencies are per call.

## Verdict per gap (real calls, 8 tickers; AAPL MSFT NVDA TMPV.NS RELIANCE.NS TCS.BO INFY.NS HDFCBANK.NS)

| # | Gap | Winner | What is still open |
|---|---|---|---|
| 1 | **Period EPS** | **Quarterly: `quoteSummary.earningsHistory` (reported EPS, last 4 quarters, 8/8 tickers, with quarter-end dates).** Annual: *derived* `netIncomeCommonStockholders ÷ period-end shares` (tagged derived), only when no discontinued operations and statement currency = price currency. `fundamentalsTimeSeries` basic/diluted EPS and `dilutedAverageShares` are **null for 8/8** (both `financials` and `all` modules). | Only the last 4 quarters have reported EPS; older quarters and annual years are derived or unavailable. Derived annual EPS uses *period-end* shares (weighted-average shares do not exist), so it is approximate (AAPL derived 9.10 vs 4 reported quarters sum 8.97). TMPV.NS: Yahoo's own numbers disagree with each other (4 reported quarters sum to 12.05, TTM = −6.68; demerger) — we show what Yahoo says, no reconciliation. |
| 2 | **EBITDA** | **`normalizedEBITDA` from the statements (7/8 tickers) labelled "normalized"; TTM from `financialData.ebitda`; fallback derived `operatingIncome + D&A` (cash-flow `depreciationAndAmortization`).** Plain `EBITDA` is **null for 8/8**. | Banks (HDFCBANK.NS) have no EBITDA at all → unavailable. Normalized ≠ plain: it adjusts for unusual items (MSFT normalized 201.8B vs derived 193.8B; TMPV.NS normalized +246B vs derived −81B). Both are labelled; no silent substitution. |
| 3 | **ESG** | **None. Dead.** `esgScores` is rejected by the library (`invalid options`) and, with option validation off, the endpoint answers "No fundamentals data found" for **0/10** tickers (US and India). | ESG tab stays hidden everywhere. Real coverage: 0%. |
| 4 | **India gainers/losers/most active** | **Batch-quote Nifty 50 + Next 50 (config list).** 99/101 symbols resolved in one 263 ms call; numbers match Yahoo's own web pages and 3 other Yahoo endpoints exactly (see table). | The constituent list is **my best-effort list, not downloaded from NSE** (I may not scrape NSE/BSE). 2 symbols (LTIM.NS, ICICIPRULI.NS) no longer resolve and were pruned. Review the lists against the index provider (`lastReviewed` is stored in each JSON). "Most active" is ranked by traded value (price × volume) because Yahoo has no India screener. During India's closed hours the numbers are the last session's. |
| 5 | **India news by ticker** | **Order for India: Google News RSS (headlines; 100 items, 5/5 tickers, newest 5–11 h old) + Tavily (article text; 8 items with text for 4/5, only 1 for TMPV.NS). Yahoo search is not worth calling for India** (by ticker: 0 items 5/5; by name: 0–10 items, mostly unrelated "ADR" roundups). **US: Yahoo news first** (10 items, minutes old), Tavily for text. | Google RSS has no article text, titles often include the publisher suffix, and some items are generic market roundups (needs a relevance filter). **Terms-of-use caveat:** Google News RSS is meant for feed readers; programmatic use is a grey area. It needs no dependency (simple hand-written parser) and is behind a switch (`NEWS_GOOGLE_RSS`); please decide if you want it on. |
| 6 | **Industry peers** | **Universe-based (same industry, same region, nearest market cap, ≤5, no cross-listings).** Same-industry hit rate vs Yahoo "also viewed": NVDA 5/5 vs 1/5, TMPV.NS 5/5 vs 0/5, TCS.BO 4/4 vs 2/5, AAPL 0/5 (sector fallback) vs 0/5, RELIANCE.NS 2/5 industry + 3 sector vs 0/5. Universe: 593 symbols, built in 77 s, cached 7 days. | Yahoo classifies AAPL as "Consumer Electronics" (no other S&P 500 company shares it), so peers fall back to sector (Technology) and the response says `matchLevel: sector`. RELIANCE.NS industry has only 2 peers in Nifty 100. Region coverage: US (S&P 500) and India (Nifty 100) only; other regions → unavailable. |

Also learned: statement amounts can be in a **different currency than the price** (INFY.NS net income 3.31B looks USD, price is INR); the UI must show `financialCurrency` next to statements (it is available from `financialData.financialCurrency`).

---
## Appendix A — Period EPS

Option 1: `fundamentalsTimeSeries` (financials / all, annual / quarterly). Option 2: `quoteSummary.earningsHistory` (reported). Option 3: derived.

| ticker | FTS basicEPS | FTS dilutedEPS | FTS dilutedAvgShares | earningsHistory (last 4 quarters, reported) | derived annual NI÷period-end shares | quote TTM EPS |
|---|---|---|---|---|---|---|
| AAPL | null | null | null | 2025-12-31: 2.84<br>2026-03-31: 2.01<br>2026-06-30: 2.02<br>2026-09-30: 2.1 | 9.095 (NI 132.18B, shares 14.53B) | 8.98 |
| MSFT | null | null | null | 2025-12-31: 4.14<br>2026-03-31: 4.27<br>2026-06-30: 4.74<br>2026-09-30: 4.89 | 18.005 (NI 133.75B, shares 7.43B) | 17.74 |
| NVDA | null | null | null | 2026-01-31: 1.62<br>2026-04-30: 1.87<br>2026-07-31: 2.22<br>2026-10-31: 2.68 | 4.94 (NI 120.07B, shares 24.30B) | 9.31 |
| TMPV.NS | null | null | null | 2025-12-31: -6.271<br>2026-03-31: 15.452<br>2026-06-30: 2.147<br>2026-09-30: 0.724 | 223.741 (NI 823.90B, shares 3.68B) | -6.68 |
| RELIANCE.NS | null | null | null | 2025-12-31: 13.78<br>2026-03-31: 12.54<br>2026-06-30: 15.48<br>2026-09-30: 18.88 | 59.69 (NI 807.75B, shares 13.53B) | 60.68 |
| TCS.BO | null | null | null | 2025-12-31: 36.586<br>2026-03-31: 37.92<br>2026-06-30: 38.281<br>2026-09-30: 38.37 | 136.011 (NI 492.10B, shares 3.62B) | 142.66 |
| INFY.NS | null | null | null | 2025-12-31: 18.5<br>2026-03-31: 20.98<br>2026-06-30: 19.17<br>2026-09-30: 19.3 | 0.819 (NI 3.31B, shares 4.05B) | 75.1 |
| HDFCBANK.NS | null | null | null | 2025-12-31: 12.08<br>2026-03-31: 12.45<br>2026-06-30: 12.35<br>2026-09-30: 12.63 | 45.786 (NI 704.79B, shares 15.39B) | 45.75 |

## Appendix B — EBITDA

| ticker | annual EBITDA | annual normalizedEBITDA | operatingIncome | D&A (cash flow) | derived OI+D&A | quarterly normalized | quarterly derived | TTM financialData.ebitda |
|---|---|---|---|---|---|---|---|---|
| AAPL | null | 171.49B | 158.06B | 13.42B | 171.49B | 39.08B | 39.08B | 171.49B |
| MSFT | null | 201.79B | 155.24B | 38.53B | 193.77B | 58.69B | 57.66B | 205.69B |
| NVDA | null | 144.55B | 130.39B | 2.84B | 133.23B | 65.09B | 64.86B | 243.28B |
| TMPV.NS | null | 246.15B | -283.63B | 202.53B | -81.10B | 62.17B | -36.31B | 173.30B |
| RELIANCE.NS | null | 2020.76B | 1213.77B | 576.88B | 1790.65B | 470.94B | null | 1868.89B |
| TCS.BO | null | 759.40B | 670.22B | 55.60B | 725.82B | 201.52B | 188.15B | 728.51B |
| INFY.NS | null | 5.01B | 4.09B | 0.55B | 4.64B | 1.15B | 1.22B | 4.90B |
| HDFCBANK.NS | null | null | null | 61.83B | null | null | null | null |

## Appendix C — ESG (`esgScores`, 10 tickers)

| ticker | default options | options validation off |
|---|---|---|
| AAPL | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: AAPL |
| MSFT | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: MSFT |
| NVDA | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: NVDA |
| TSLA | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: TSLA |
| JPM | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: JPM |
| XOM | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: XOM |
| RELIANCE.NS | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: RELIANCE.NS |
| INFY.NS | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: INFY.NS |
| TCS.NS | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: TCS.NS |
| HDFCBANK.NS | ERR yahooFinance.quoteSummary called with invalid options. | ERR No fundamentals data found for symbol: HDFCBANK.NS |

## Appendix D — India movers (Nifty 50 + Next 50, one batch call)

Batch: 101 symbols requested, 99 returned in 263 ms. Unresolved: ICICIPRULI.NS, LTIM.NS. Market state at probe: POSTPOST.

Top gainers (symbol, price, %, volume): TVSMOTOR.NS 4480 3.7 976407 · TMPV.NS 266.65 3.35 25691509 · JSWENERGY.NS 493.75 3.23 9327442 · AXISBANK.NS 1467.5 3.05 9095198 · BAJAJHLDNG.NS 12175 2.89 52495

Top losers: DRREDDY.NS 1367.8 -3.47 2940251 · CGPOWER.NS 785.1 -2.34 2681878 · ADANIGREEN.NS 1158 -2.28 3051536 · INFY.NS 1204 -1.95 17731099 · ADANIENT.NS 2475.4 -1.48 2854705

Most active by traded value: HDFCBANK.NS 867.65 26257524 · INFY.NS 1204 17731099 · RELIANCE.NS 1284.7 13765575 · ICICIBANK.NS 1674 8238024 · AXISBANK.NS 1467.5 9095198

**Cross-check** (four Yahoo API paths + Yahoo's own web page, read with a real browser):

| symbol | batch quote | single quote | quoteSummary | last chart close | Yahoo web page |
|---|---|---|---|---|---|
| TVSMOTOR.NS | 4480 (3.70%) | 4480 (3.70%) | 4480 (3.70%) | 4480 | 4,480.00 (+3.70%) |
| TCS.NS | 2646.6 (-0.88%) | 2646.6 (-0.88%) | 2646.6 (-0.88%) | 2646.6 | 2,646.60 (-0.88%) |
| RELIANCE.NS | 1284.7 (0.46%) | 1284.7 (0.46%) | 1284.7 (0.46%) | 1284.7 | 1,284.70 (+0.46%) |

## Appendix E — India news (count / relevant / newest age in hours / has text / latency)

| ticker | Yahoo by ticker | Yahoo bare ticker | Yahoo longName | Yahoo shortName | Tavily | Google News RSS |
|---|---|---|---|---|---|---|
| TMPV.NS | n=0 rel=0 age=nullh 347ms | n=0 rel=0 age=nullh 711ms | n=0 rel=0 age=nullh 425ms | n=0 rel=0 age=nullh 391ms | n=1 rel=- age=nullh text=1 3392ms | n=100 rel=- age=7.5h 733ms |
| RELIANCE.NS | n=0 rel=0 age=nullh 387ms | n=10 rel=4 age=0.7h 559ms | n=0 rel=0 age=nullh 344ms | n=1 rel=1 age=923.3h 362ms | n=8 rel=- age=8.9h text=8 2525ms | n=100 rel=- age=10.8h 499ms |
| TCS.BO | n=0 rel=0 age=nullh 309ms | n=10 rel=6 age=34.4h 428ms | n=0 rel=0 age=nullh 337ms | n=0 rel=0 age=nullh 319ms | n=8 rel=- age=53.4h text=8 3475ms | n=100 rel=- age=6.5h 493ms |
| INFY.NS | n=0 rel=0 age=nullh 398ms | n=10 rel=10 age=50.7h 599ms | n=10 rel=10 age=50.7h 578ms | n=10 rel=10 age=50.7h 808ms | n=8 rel=- age=2.4h text=8 2529ms | n=100 rel=- age=7.2h 863ms |
| HDFCBANK.NS | n=0 rel=0 age=nullh 422ms | n=0 rel=0 age=nullh 344ms | n=10 rel=4 age=2.7h 469ms | n=10 rel=4 age=2.7h 416ms | n=8 rel=- age=24.4h text=8 2354ms | n=100 rel=- age=4.9h 539ms |

## Appendix F — Peers (universe: 593 symbols built in 77117 ms; unresolved & pruned: LTIM.NS, DAY, DFS, HES, HOLX, JNPR, MMC, WBA)

| ticker | target (sector / industry) | universe peers [industry] | Yahoo 'also viewed' [industry] | same-industry as target (Yahoo) |
|---|---|---|---|---|
| AAPL | Technology / Consumer Electronics | matchLevel **sector**<br>MSFT [Software - Infrastructure] mcap 3279B<br>NVDA [Semiconductors] mcap 3068B<br>AVGO [Semiconductors] mcap 1674B<br>MU [Semiconductors] mcap 861B<br>AMD [Semiconductors] mcap 696B | AMZN [Internet Retail] mcap 2733B<br>TSLA [Auto Manufacturers] mcap 1371B<br>GOOG [Internet Content & Information] mcap 3245B<br>META [Internet Content & Information] mcap 1751B<br>MSFT [Software - Infrastructure] mcap 3279B | 0/5 |
| NVDA | Technology / Semiconductors | matchLevel **industry**<br>AVGO [Semiconductors] mcap 1674B<br>MU [Semiconductors] mcap 861B<br>AMD [Semiconductors] mcap 696B<br>INTC [Semiconductors] mcap 292B<br>TXN [Semiconductors] mcap 254B | TSLA [Auto Manufacturers] mcap 1371B<br>AMZN [Internet Retail] mcap 2733B<br>AAPL [Consumer Electronics] mcap 4956B<br>AMD [Semiconductors] mcap 696B<br>META [Internet Content & Information] mcap 1751B | 1/5 |
| TMPV.NS | Consumer Cyclical / Auto Manufacturers | matchLevel **industry**<br>TVSMOTOR.NS [Auto Manufacturers] mcap 2129B<br>EICHERMOT.NS [Auto Manufacturers] mcap 2279B<br>BAJAJ-AUTO.NS [Auto Manufacturers] mcap 2869B<br>M&M.NS [Auto Manufacturers] mcap 4179B<br>MARUTI.NS [Auto Manufacturers] mcap 4323B | TATASTEEL.NS [Steel] mcap 2012B<br>TATAPOWER.NS [Utilities - Independent Power Producers] mcap 1049B<br>INFY.NS [Information Technology Services] mcap 4877B<br>ITC.NS [Tobacco] mcap 3829B<br>SBIN.NS [Banks - Regional] mcap 10532B | 0/5 |
| RELIANCE.NS | Energy / Oil & Gas Refining & Marketing | matchLevel **industry+sector**<br>IOC.NS [Oil & Gas Refining & Marketing] mcap 2074B<br>HINDPETRO.NS [Oil & Gas Refining & Marketing] mcap 837B<br>ADANIENT.NS [Thermal Coal] mcap 3351B<br>ONGC.NS [Oil & Gas Integrated] mcap 2759B<br>COALINDIA.NS [Thermal Coal] mcap 2401B | HDFCBANK.NS [Banks - Regional] mcap 13392B<br>TCS.NS [Information Technology Services] mcap 9576B<br>ICICIBANK.NS [Banks - Regional] mcap 12031B<br>SBIN.NS [Banks - Regional] mcap 10532B<br>LT.NS [Engineering & Construction] mcap 5729B | 0/5 |
| TCS.BO | Technology / Information Technology Services | matchLevel **industry**<br>INFY.NS [Information Technology Services] mcap 4877B<br>HCLTECH.NS [Information Technology Services] mcap 4158B<br>WIPRO.NS [Information Technology Services] mcap 1957B<br>TECHM.NS [Information Technology Services] mcap 1784B | INFY.BO [Information Technology Services] mcap 4881B<br>WIPRO.BO [Information Technology Services] mcap 1954B<br>HDFCBANK.BO [Banks - Regional] mcap 13407B<br>ITC.BO [Tobacco] mcap 3822B<br>ICICIBANK.BO [Banks - Regional] mcap 12045B | 2/5 |
