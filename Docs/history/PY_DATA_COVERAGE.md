# Python data coverage: field-by-field vs Node

Same legend as `PY_DIFF_REPORT.md`. Node is the reference.

## Explained differences

- **E1, empty padding rows.** For the oldest periods yahoo-finance2 returns rows in which every mapped field is null (Yahoo pads the time series); Node counts them against the 5 (annual) / 8 (quarterly) row limit. Python omits rows Yahoo has no data for. No value differs; only empty columns (all dashes in the UI) are absent.
- **E2, reported zeros.** When Yahoo reports an actual `0` (for example `repaymentOfDebt` in a quarter without repayments) yahoo-finance2 delivers it as missing and Node shows `null`; Python keeps the `0`, which is what the source says (project rule: zero only when the source says zero).
- **E4, upstream rate limits during repeated test runs.** Google News (RSS) and Yahoo search answer `429` to a process that is hit by many consecutive regression runs. The backend that was limited at the moment of the comparison reports `status: partial` with the failed source listed (design: one source failing never hides the others), so its headline set is smaller (for example Tavily only). This is graceful degradation, not a data difference.
- **E3, time-dependent data.** News (Google RSS, Tavily search, Yahoo news) and the 24 h-cached `/fund` ratios in a long-running Node process move between calls (for example `dividends.yield` 0.8 in Node's cache against 0.78 fetched live; a fresh Node call returns 0.0078 as Python does). The set of news sources, counts and aliases are identical; the exact headlines and `news.tone` follow the minute of the request. `sources` lists are in completion order in both backends.

## Summary

| symbol | area | = | ≈ | ≠ | ∅ |
|---|---|---|---|---|---|
| AAPL | evidence | 81 | 0 | 0 | 2 |
| AAPL | stats | 30 | 0 | 0 | 0 |
| AAPL | stmt income/annual | 37 | 0 | 0 | 4 |
| AAPL | stmt income/quarterly | 44 | 0 | 0 | 6 |
| AAPL | stmt balance/annual | 48 | 0 | 0 | 1 |
| AAPL | stmt balance/quarterly | 60 | 0 | 0 | 2 |
| AAPL | stmt cashflow/annual | 24 | 0 | 0 | 1 |
| AAPL | stmt cashflow/quarterly | 30 | 0 | 0 | 2 |
| AAPL | about | 18 | 0 | 0 | 0 |
| AAPL | chart | 8 | 0 | 0 | 0 |
| MSFT | evidence | 80 | 0 | 3 | 0 |
| MSFT | stats | 28 | 0 | 2 | 0 |
| MSFT | stmt income/annual | 40 | 0 | 0 | 0 |
| MSFT | stmt income/quarterly | 49 | 0 | 0 | 1 |
| MSFT | stmt balance/annual | 48 | 0 | 0 | 1 |
| MSFT | stmt balance/quarterly | 60 | 0 | 0 | 2 |
| MSFT | stmt cashflow/annual | 24 | 0 | 0 | 1 |
| MSFT | stmt cashflow/quarterly | 27 | 0 | 3 | 2 |
| MSFT | about | 18 | 0 | 0 | 0 |
| MSFT | chart | 8 | 0 | 0 | 0 |
| NVDA | evidence | 82 | 0 | 1 | 0 |
| NVDA | stats | 30 | 0 | 0 | 0 |
| NVDA | stmt income/annual | 40 | 0 | 0 | 0 |
| NVDA | stmt income/quarterly | 48 | 0 | 0 | 2 |
| NVDA | stmt balance/annual | 47 | 0 | 0 | 2 |
| NVDA | stmt balance/quarterly | 59 | 0 | 0 | 2 |
| NVDA | stmt cashflow/annual | 22 | 0 | 2 | 1 |
| NVDA | stmt cashflow/quarterly | 25 | 0 | 2 | 3 |
| NVDA | about | 18 | 0 | 0 | 0 |
| NVDA | chart | 8 | 0 | 0 | 0 |
| JPM | evidence | 68 | 0 | 0 | 15 |
| JPM | stats | 29 | 0 | 0 | 1 |
| JPM | stmt income/annual | 20 | 0 | 0 | 21 |
| JPM | stmt income/quarterly | 24 | 0 | 0 | 27 |
| JPM | stmt balance/annual | 36 | 0 | 0 | 12 |
| JPM | stmt balance/quarterly | 45 | 0 | 0 | 17 |
| JPM | stmt cashflow/annual | 20 | 0 | 0 | 4 |
| JPM | stmt cashflow/quarterly | 25 | 0 | 0 | 5 |
| JPM | about | 18 | 0 | 0 | 0 |
| JPM | chart | 8 | 0 | 0 | 0 |
| TMPV.NS | evidence | 62 | 0 | 12 | 9 |
| TMPV.NS | stats | 29 | 0 | 0 | 1 |
| TMPV.NS | stmt income/annual | 37 | 0 | 0 | 4 |
| TMPV.NS | stmt income/quarterly | 44 | 0 | 0 | 8 |
| TMPV.NS | stmt balance/annual | 48 | 0 | 0 | 1 |
| TMPV.NS | stmt balance/quarterly | 48 | 0 | 0 | 0 |
| TMPV.NS | stmt cashflow/annual | 20 | 0 | 3 | 2 |
| TMPV.NS | stmt cashflow/quarterly | 1 | 0 | 0 | 0 |
| TMPV.NS | about | 17 | 0 | 0 | 1 |
| TMPV.NS | chart | 8 | 0 | 0 | 0 |
| RELIANCE.NS | evidence | 81 | 0 | 0 | 2 |
| RELIANCE.NS | stats | 30 | 0 | 0 | 0 |
| RELIANCE.NS | stmt income/annual | 35 | 0 | 0 | 6 |
| RELIANCE.NS | stmt income/quarterly | 39 | 0 | 0 | 11 |
| RELIANCE.NS | stmt balance/annual | 48 | 0 | 0 | 0 |
| RELIANCE.NS | stmt balance/quarterly | 36 | 0 | 0 | 12 |
| RELIANCE.NS | stmt cashflow/annual | 20 | 0 | 0 | 5 |
| RELIANCE.NS | stmt cashflow/quarterly | 1 | 0 | 0 | 0 |
| RELIANCE.NS | about | 16 | 0 | 0 | 2 |
| RELIANCE.NS | chart | 8 | 0 | 0 | 0 |
| HDFCBANK.NS | evidence | 69 | 0 | 0 | 14 |
| HDFCBANK.NS | stats | 29 | 0 | 0 | 1 |
| HDFCBANK.NS | stmt income/annual | 20 | 0 | 0 | 20 |
| HDFCBANK.NS | stmt income/quarterly | 8 | 0 | 0 | 12 |
| HDFCBANK.NS | stmt balance/annual | 36 | 0 | 0 | 12 |
| HDFCBANK.NS | stmt balance/quarterly | 33 | 0 | 0 | 15 |
| HDFCBANK.NS | stmt cashflow/annual | 21 | 0 | 0 | 3 |
| HDFCBANK.NS | stmt cashflow/quarterly | 1 | 0 | 0 | 0 |
| HDFCBANK.NS | about | 17 | 0 | 0 | 1 |
| HDFCBANK.NS | chart | 8 | 0 | 0 | 0 |
| **all** | | **2304** | **0** | **28** | **279** |

## AAPL

### Stats metrics (`/stats`)

| metric | Node | Python | diff |
|---|---|---|---|
| price | 338.65 | 338.65 | =  |
| change | -2.7799988 | -2.7799988 | =  |
| changePercent | -0.81422216 | -0.81422216 | =  |
| previousClose | 341.43 | 341.43 | =  |
| open | 341.13 | 341.13 | =  |
| dayHigh | 342.3525 | 342.3525 | =  |
| dayLow | 338.17 | 338.17 | =  |
| volume | 41328814 | 41328814 | =  |
| averageVolume | 42446746 | 42446746 | =  |
| marketCap | 4921323159552 | 4921323159552 | =  |
| yearHigh | 360.83 | 360.83 | =  |
| yearLow | 243.42 | 243.42 | =  |
| peTTM | 37.711582 | 37.711582 | =  |
| forwardPE | 32.02988 | 32.02988 | =  |
| epsTTM | 8.98 | 8.98 | =  |
| dividendYield | 0.32 | 0.32 | =  |
| dividendRate | 1.08 | 1.08 | =  |
| exDividendDate | 2026-11-12 | 2026-11-12 | =  |
| beta | 1.071 | 1.071 | =  |
| sharesOutstanding | 14532182000 | 14532182000 | =  |
| priceToBook | 43.90639 | 43.90639 | =  |
| ebitdaTTM | 171486003200 | 171486003200 | =  |
| revenueTTM | 478833999872 | 478833999872 | =  |
| _name_ | Apple Inc. | Apple Inc. | = |
| _currency_ | USD | USD | = |
| _financialCurrency_ | USD | USD | = |
| _exchange_ | NasdaqGS | NasdaqGS | = |
| _quoteType_ | EQUITY | EQUITY | = |
| _timezone_ | America/New_York | America/New_York | = |
| _marketState_ | CLOSED | CLOSED | = |

### Statements: income / annual

Periods: Node ['2026-09-30', '2025-09-30', '2024-09-30', '2023-09-30', '2022-09-30'] · Python ['2026-09-30', '2025-09-30', '2024-09-30', '2023-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-09-30 | _period_ | empty padding row (1 values) | omitted | ∅ explained (E1) |

Fields compared: = 37 · ≈ 0 · ≠ 0 · ∅ 4 (only non-identical rows listed)

### Statements: income / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 44 · ≈ 0 · ≠ 0 · ∅ 6 (only non-identical rows listed)

### Statements: balance / annual

Periods: Node ['2026-09-30', '2025-09-30', '2024-09-30', '2023-09-30', '2022-09-30'] · Python ['2026-09-30', '2025-09-30', '2024-09-30', '2023-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-09-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 48 · ≈ 0 · ≠ 0 · ∅ 1 (only non-identical rows listed)

### Statements: balance / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30', '2025-06-30', '2025-03-31'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2025-06-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |
| 2025-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 60 · ≈ 0 · ≠ 0 · ∅ 2 (only non-identical rows listed)

### Statements: cashflow / annual

Periods: Node ['2026-09-30', '2025-09-30', '2024-09-30', '2023-09-30', '2022-09-30'] · Python ['2026-09-30', '2025-09-30', '2024-09-30', '2023-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-09-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 24 · ≈ 0 · ≠ 0 · ∅ 1 (only non-identical rows listed)

### Statements: cashflow / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30', '2025-06-30', '2025-03-31'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2025-06-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |
| 2025-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 30 · ≈ 0 · ≠ 0 · ∅ 2 (only non-identical rows listed)

### About (`/about`)

| field | Node | Python | diff |
|---|---|---|---|
| symbol | AAPL | AAPL | =  |
| name | Apple Inc. | Apple Inc. | =  |
| description | Apple Inc. designs, manufactures, and m… | Apple Inc. designs, manufactures, and m… | =  |
| sector | Technology | Technology | =  |
| industry | Consumer Electronics | Consumer Electronics | =  |
| website | https://www.apple.com | https://www.apple.com | =  |
| country | United States | United States | =  |
| city | Cupertino | Cupertino | =  |
| state | CA | CA | =  |
| address | One Apple Park Way, Cupertino, CA, 9501… | One Apple Park Way, Cupertino, CA, 9501… | =  |
| phone | (408) 996-1010 | (408) 996-1010 | =  |
| employees | 167000 | 167000 | =  |
| ceo | Mr. John  Ternus | Mr. John  Ternus | =  |
| officers | ["Mr. Timothy Donald Cook", "Mr. Kevan … | ["Mr. Timothy Donald Cook", "Mr. Kevan … | =  |
| exchange | NasdaqGS | NasdaqGS | =  |
| currency | USD | USD | =  |
| quoteType | EQUITY | EQUITY | =  |
| marketCap | 4921323159552 | 4921323159552 | =  |

### Chart (`/chart`)

| range | points Node | points Python | last close Node | last close Python | interval | timezone | diff |
|---|---|---|---|---|---|---|---|
| 1D | 79 | 79 | 338.6499938964844 | 338.6499938964844 | 5m/5m | America/New_York/America/New_York | = |
| 5D | 131 | 131 | 338.6499938964844 | 338.6499938964844 | 15m/15m | America/New_York/America/New_York | = |
| 1M | 22 | 22 | 338.6499938964844 | 338.6499938964844 | 1d/1d | America/New_York/America/New_York | = |
| 6M | 127 | 127 | 338.6499938964844 | 338.6499938964844 | 1d/1d | America/New_York/America/New_York | = |
| YTD | 238 | 238 | 338.6499938964844 | 338.6499938964844 | 1d/1d | America/New_York/America/New_York | = |
| 1Y | 252 | 252 | 338.6499938964844 | 338.6499938964844 | 1d/1d | America/New_York/America/New_York | = |
| 5Y | 263 | 263 | 338.6499938964844 | 338.6499938964844 | 1wk/1wk | America/New_York/America/New_York | = |
| MAX | 505 | 505 | 338.6499938964844 | 338.6499938964844 | 1mo/1mo | America/New_York/America/New_York | = |

## MSFT

### Stats metrics (`/stats`)

| metric | Node | Python | diff |
|---|---|---|---|
| price | 439.91 | 439.91 | =  |
| change | -1.6900024 | -1.6900024 | =  |
| changePercent | -0.38269982 | -0.38269982 | =  |
| previousClose | 441.6 | 441.6 | =  |
| open | 436.36 | 436.36 | =  |
| dayHigh | 443.25 | 443.25 | =  |
| dayLow | 435.701 | 435.701 | =  |
| volume | 26952546 | 26952546 | =  |
| averageVolume | 25142607 | 25142607 | =  |
| marketCap | 3266857140224 | 3266857140224 | =  |
| yearHigh | 559.15 | 559.15 | =  |
| yearLow | 349.2 | 349.2 | =  |
| peTTM | 22.959812 | 24.797632 | ≠ Δ=1.83782 (8.005%) |
| forwardPE | 18.130472 | 18.130472 | =  |
| epsTTM | 19.16 | 17.74 | ≠ Δ=-1.42 (7.411%) |
| dividendYield | 0.89 | 0.89 | =  |
| dividendRate | 3.92 | 3.92 | =  |
| exDividendDate | 2027-02-18 | 2027-02-18 | =  |
| beta | 1.057 | 1.057 | =  |
| sharesOutstanding | 7426194552 | 7426194552 | =  |
| priceToBook | 6.9440103 | 6.9440103 | =  |
| ebitdaTTM | 205690994688 | 205690994688 | =  |
| revenueTTM | 346444988416 | 346444988416 | =  |
| _name_ | Microsoft Corporation | Microsoft Corporation | = |
| _currency_ | USD | USD | = |
| _financialCurrency_ | USD | USD | = |
| _exchange_ | NasdaqGS | NasdaqGS | = |
| _quoteType_ | EQUITY | EQUITY | = |
| _timezone_ | America/New_York | America/New_York | = |
| _marketState_ | CLOSED | CLOSED | = |

### Statements: income / annual

Periods: Node ['2026-06-30', '2025-06-30', '2024-06-30', '2023-06-30'] · Python ['2026-06-30', '2025-06-30', '2024-06-30', '2023-06-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 40 · ≈ 0 · ≠ 0 · ∅ 0 (only non-identical rows listed)

### Statements: income / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 49 · ≈ 0 · ≠ 0 · ∅ 1 (only non-identical rows listed)

### Statements: balance / annual

Periods: Node ['2026-06-30', '2025-06-30', '2024-06-30', '2023-06-30', '2022-06-30'] · Python ['2026-06-30', '2025-06-30', '2024-06-30', '2023-06-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-06-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 48 · ≈ 0 · ≠ 0 · ∅ 1 (only non-identical rows listed)

### Statements: balance / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30', '2025-06-30', '2025-03-31'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2025-06-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |
| 2025-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 60 · ≈ 0 · ≠ 0 · ∅ 2 (only non-identical rows listed)

### Statements: cashflow / annual

Periods: Node ['2026-06-30', '2025-06-30', '2024-06-30', '2023-06-30', '2022-06-30'] · Python ['2026-06-30', '2025-06-30', '2024-06-30', '2023-06-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-06-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 24 · ≈ 0 · ≠ 0 · ∅ 1 (only non-identical rows listed)

### Statements: cashflow / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30', '2025-06-30', '2025-03-31'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2026-06-30 | repaymentOfDebt | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |
| 2026-03-31 | repaymentOfDebt | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |
| 2025-09-30 | repaymentOfDebt | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |
| 2025-06-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |
| 2025-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 27 · ≈ 0 · ≠ 3 · ∅ 2 (only non-identical rows listed)

### About (`/about`)

| field | Node | Python | diff |
|---|---|---|---|
| symbol | MSFT | MSFT | =  |
| name | Microsoft Corporation | Microsoft Corporation | =  |
| description | Microsoft Corporation, a technology com… | Microsoft Corporation, a technology com… | =  |
| sector | Technology | Technology | =  |
| industry | Software - Infrastructure | Software - Infrastructure | =  |
| website | https://www.microsoft.com | https://www.microsoft.com | =  |
| country | United States | United States | =  |
| city | Redmond | Redmond | =  |
| state | WA | WA | =  |
| address | One Microsoft Way, Redmond, WA, 98052-6… | One Microsoft Way, Redmond, WA, 98052-6… | =  |
| phone | 425 882 8080 | 425 882 8080 | =  |
| employees | 223000 | 223000 | =  |
| ceo | Mr. Satya  Nadella | Mr. Satya  Nadella | =  |
| officers | ["Mr. Satya  Nadella", "Mr. Bradford L.… | ["Mr. Satya  Nadella", "Mr. Bradford L.… | =  |
| exchange | NasdaqGS | NasdaqGS | =  |
| currency | USD | USD | =  |
| quoteType | EQUITY | EQUITY | =  |
| marketCap | 3266857140224 | 3266857140224 | =  |

### Chart (`/chart`)

| range | points Node | points Python | last close Node | last close Python | interval | timezone | diff |
|---|---|---|---|---|---|---|---|
| 1D | 79 | 79 | 439.9100036621094 | 439.9100036621094 | 5m/5m | America/New_York/America/New_York | = |
| 5D | 131 | 131 | 439.9100036621094 | 439.9100036621094 | 15m/15m | America/New_York/America/New_York | = |
| 1M | 22 | 22 | 439.9100036621094 | 439.9100036621094 | 1d/1d | America/New_York/America/New_York | = |
| 6M | 127 | 127 | 439.9100036621094 | 439.9100036621094 | 1d/1d | America/New_York/America/New_York | = |
| YTD | 238 | 238 | 439.9100036621094 | 439.9100036621094 | 1d/1d | America/New_York/America/New_York | = |
| 1Y | 252 | 252 | 439.9100036621094 | 439.9100036621094 | 1d/1d | America/New_York/America/New_York | = |
| 5Y | 263 | 263 | 439.9100036621094 | 439.9100036621094 | 1wk/1wk | America/New_York/America/New_York | = |
| MAX | 491 | 491 | 439.9100036621094 | 439.9100036621094 | 1mo/1mo | America/New_York/America/New_York | = |

## NVDA

### Stats metrics (`/stats`)

| metric | Node | Python | diff |
|---|---|---|---|
| price | 127.53 | 127.53 | =  |
| change | 1.9599991 | 1.9599991 | =  |
| changePercent | 1.5608816 | 1.5608816 | =  |
| previousClose | 125.57 | 125.57 | =  |
| open | 125.33 | 125.33 | =  |
| dayHigh | 128.92 | 128.92 | =  |
| dayLow | 123.88 | 123.88 | =  |
| volume | 273731713 | 273731713 | =  |
| averageVolume | 207673160 | 207673160 | =  |
| marketCap | 3060719943680 | 3060719943680 | =  |
| yearHigh | 243.37 | 243.37 | =  |
| yearLow | 123.88 | 123.88 | =  |
| peTTM | 13.6981735 | 13.6981735 | =  |
| forwardPE | 7.658668 | 7.658668 | =  |
| epsTTM | 9.31 | 9.31 | =  |
| dividendYield | 0.7799999999999999 | 0.7799999999999999 | =  |
| dividendRate | 1 | 1.0 | =  |
| exDividendDate | 2026-12-02 | 2026-12-02 | =  |
| beta | 2.318 | 2.318 | =  |
| sharesOutstanding | 24000000000 | 24000000000 | =  |
| priceToBook | 11.507851 | 11.507851 | =  |
| ebitdaTTM | 243280003072 | 243280003072 | =  |
| revenueTTM | 361808003072 | 361808003072 | =  |
| _name_ | NVIDIA Corporation | NVIDIA Corporation | = |
| _currency_ | USD | USD | = |
| _financialCurrency_ | USD | USD | = |
| _exchange_ | NasdaqGS | NasdaqGS | = |
| _quoteType_ | EQUITY | EQUITY | = |
| _timezone_ | America/New_York | America/New_York | = |
| _marketState_ | CLOSED | CLOSED | = |

### Statements: income / annual

Periods: Node ['2026-01-31', '2025-01-31', '2024-01-31', '2023-01-31'] · Python ['2026-01-31', '2025-01-31', '2024-01-31', '2023-01-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 40 · ≈ 0 · ≠ 0 · ∅ 0 (only non-identical rows listed)

### Statements: income / quarterly

Periods: Node ['2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31', '2025-07-31'] · Python ['2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31', '2025-07-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 48 · ≈ 0 · ≠ 0 · ∅ 2 (only non-identical rows listed)

### Statements: balance / annual

Periods: Node ['2026-01-31', '2025-01-31', '2024-01-31', '2023-01-31', '2022-01-31'] · Python ['2026-01-31', '2025-01-31', '2024-01-31', '2023-01-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-01-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 47 · ≈ 0 · ≠ 0 · ∅ 2 (only non-identical rows listed)

### Statements: balance / quarterly

Periods: Node ['2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31', '2025-07-31', '2025-04-30'] · Python ['2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31', '2025-07-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2025-04-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 59 · ≈ 0 · ≠ 0 · ∅ 2 (only non-identical rows listed)

### Statements: cashflow / annual

Periods: Node ['2026-01-31', '2025-01-31', '2024-01-31', '2023-01-31', '2022-01-31'] · Python ['2026-01-31', '2025-01-31', '2024-01-31', '2023-01-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2026-01-31 | repaymentOfDebt | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |
| 2023-01-31 | repaymentOfDebt | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |
| 2022-01-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 22 · ≈ 0 · ≠ 2 · ∅ 1 (only non-identical rows listed)

### Statements: cashflow / quarterly

Periods: Node ['2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31', '2025-07-31'] · Python ['2026-07-31', '2026-04-30', '2026-01-31', '2025-10-31', '2025-07-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2026-01-31 | repaymentOfDebt | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |
| 2025-10-31 | repaymentOfDebt | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |

Fields compared: = 25 · ≈ 0 · ≠ 2 · ∅ 3 (only non-identical rows listed)

### About (`/about`)

| field | Node | Python | diff |
|---|---|---|---|
| symbol | NVDA | NVDA | =  |
| name | NVIDIA Corporation | NVIDIA Corporation | =  |
| description | NVIDIA Corporation operates as a data c… | NVIDIA Corporation operates as a data c… | =  |
| sector | Technology | Technology | =  |
| industry | Semiconductors | Semiconductors | =  |
| website | https://www.nvidia.com | https://www.nvidia.com | =  |
| country | United States | United States | =  |
| city | Santa Clara | Santa Clara | =  |
| state | CA | CA | =  |
| address | 2788 San Tomas Expressway, Santa Clara,… | 2788 San Tomas Expressway, Santa Clara,… | =  |
| phone | 408 486 2000 | 408 486 2000 | =  |
| employees | 42000 | 42000 | =  |
| ceo | Mr. Jen-Hsun  Huang | Mr. Jen-Hsun  Huang | =  |
| officers | ["Mr. Jen-Hsun  Huang", "Ms. Colette M.… | ["Mr. Jen-Hsun  Huang", "Ms. Colette M.… | =  |
| exchange | NasdaqGS | NasdaqGS | =  |
| currency | USD | USD | =  |
| quoteType | EQUITY | EQUITY | =  |
| marketCap | 3060719943680 | 3060719943680 | =  |

### Chart (`/chart`)

| range | points Node | points Python | last close Node | last close Python | interval | timezone | diff |
|---|---|---|---|---|---|---|---|
| 1D | 79 | 79 | 127.52999877929688 | 127.52999877929688 | 5m/5m | America/New_York/America/New_York | = |
| 5D | 131 | 131 | 127.52999877929688 | 127.52999877929688 | 15m/15m | America/New_York/America/New_York | = |
| 1M | 22 | 22 | 127.52999877929688 | 127.52999877929688 | 1d/1d | America/New_York/America/New_York | = |
| 6M | 127 | 127 | 127.52999877929688 | 127.52999877929688 | 1d/1d | America/New_York/America/New_York | = |
| YTD | 238 | 238 | 127.52999877929688 | 127.52999877929688 | 1d/1d | America/New_York/America/New_York | = |
| 1Y | 252 | 252 | 127.52999877929688 | 127.52999877929688 | 1d/1d | America/New_York/America/New_York | = |
| 5Y | 263 | 263 | 127.52999877929688 | 127.52999877929688 | 1wk/1wk | America/New_York/America/New_York | = |
| MAX | 337 | 337 | 127.52999877929688 | 127.52999877929688 | 1mo/1mo | America/New_York/America/New_York | = |

## JPM

### Stats metrics (`/stats`)

| metric | Node | Python | diff |
|---|---|---|---|
| price | 302.9 | 302.9 | =  |
| change | -0.27999878 | -0.27999878 | =  |
| changePercent | -0.09235398 | -0.09235398 | =  |
| previousClose | 303.18 | 303.18 | =  |
| open | 301.35 | 301.35 | =  |
| dayHigh | 307.18 | 307.18 | =  |
| dayLow | 301 | 301.0 | =  |
| volume | 7988275 | 7988275 | =  |
| averageVolume | 7669174 | 7669174 | =  |
| marketCap | 804384145408 | 804384145408 | =  |
| yearHigh | 366.5 | 366.5 | =  |
| yearLow | 279.1 | 279.1 | =  |
| peTTM | 12.694886 | 12.694886 | =  |
| forwardPE | 11.7985115 | 11.7985115 | =  |
| epsTTM | 23.86 | 23.86 | =  |
| dividendYield | 2.18 | 2.18 | =  |
| dividendRate | 6.6 | 6.6 | =  |
| exDividendDate | 2027-01-06 | 2027-01-06 | =  |
| beta | 1.026 | 1.026 | =  |
| sharesOutstanding | 2655609509 | 2655609509 | =  |
| priceToBook | 2.2895455 | 2.2895455 | =  |
| ebitdaTTM | null | null | ∅  |
| revenueTTM | 190732992512 | 190732992512 | =  |
| _name_ | JP Morgan Chase & Co. | JP Morgan Chase & Co. | = |
| _currency_ | USD | USD | = |
| _financialCurrency_ | USD | USD | = |
| _exchange_ | NYSE | NYSE | = |
| _quoteType_ | EQUITY | EQUITY | = |
| _timezone_ | America/New_York | America/New_York | = |
| _marketState_ | CLOSED | CLOSED | = |

### Statements: income / annual

Periods: Node ['2025-12-31', '2024-12-31', '2023-12-31', '2022-12-31', '2021-12-31'] · Python ['2025-12-31', '2024-12-31', '2023-12-31', '2022-12-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2021-12-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 20 · ≈ 0 · ≠ 0 · ∅ 21 (only non-identical rows listed)

### Statements: income / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30', '2025-03-31'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2025-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 24 · ≈ 0 · ≠ 0 · ∅ 27 (only non-identical rows listed)

### Statements: balance / annual

Periods: Node ['2025-12-31', '2024-12-31', '2023-12-31', '2022-12-31'] · Python ['2025-12-31', '2024-12-31', '2023-12-31', '2022-12-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 36 · ≈ 0 · ≠ 0 · ∅ 12 (only non-identical rows listed)

### Statements: balance / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30', '2025-06-30', '2025-03-31'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2025-06-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |
| 2025-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 45 · ≈ 0 · ≠ 0 · ∅ 17 (only non-identical rows listed)

### Statements: cashflow / annual

Periods: Node ['2025-12-31', '2024-12-31', '2023-12-31', '2022-12-31'] · Python ['2025-12-31', '2024-12-31', '2023-12-31', '2022-12-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 20 · ≈ 0 · ≠ 0 · ∅ 4 (only non-identical rows listed)

### Statements: cashflow / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 25 · ≈ 0 · ≠ 0 · ∅ 5 (only non-identical rows listed)

### About (`/about`)

| field | Node | Python | diff |
|---|---|---|---|
| symbol | JPM | JPM | =  |
| name | JPMorgan Chase & Co. | JPMorgan Chase & Co. | =  |
| description | JPMorgan Chase & Co. operates as a bank… | JPMorgan Chase & Co. operates as a bank… | =  |
| sector | Financial Services | Financial Services | =  |
| industry | Banks - Diversified | Banks - Diversified | =  |
| website | https://www.jpmorganchase.com | https://www.jpmorganchase.com | =  |
| country | United States | United States | =  |
| city | New York | New York | =  |
| state | NY | NY | =  |
| address | 270 Park Avenue, New York, NY, 10017, U… | 270 Park Avenue, New York, NY, 10017, U… | =  |
| phone | 212 270 6000 | 212 270 6000 | =  |
| employees | 322964 | 322964 | =  |
| ceo | Mr. James  Dimon | Mr. James  Dimon | =  |
| officers | ["Mr. James  Dimon", "Mr. Douglas B. Pe… | ["Mr. James  Dimon", "Mr. Douglas B. Pe… | =  |
| exchange | NYSE | NYSE | =  |
| currency | USD | USD | =  |
| quoteType | EQUITY | EQUITY | =  |
| marketCap | 804384145408 | 804384145408 | =  |

### Chart (`/chart`)

| range | points Node | points Python | last close Node | last close Python | interval | timezone | diff |
|---|---|---|---|---|---|---|---|
| 1D | 79 | 79 | 302.8999938964844 | 302.8999938964844 | 5m/5m | America/New_York/America/New_York | = |
| 5D | 131 | 131 | 302.8999938964844 | 302.8999938964844 | 15m/15m | America/New_York/America/New_York | = |
| 1M | 22 | 22 | 302.8999938964844 | 302.8999938964844 | 1d/1d | America/New_York/America/New_York | = |
| 6M | 127 | 127 | 302.8999938964844 | 302.8999938964844 | 1d/1d | America/New_York/America/New_York | = |
| YTD | 238 | 238 | 302.8999938964844 | 302.8999938964844 | 1d/1d | America/New_York/America/New_York | = |
| 1Y | 252 | 252 | 302.8999938964844 | 302.8999938964844 | 1d/1d | America/New_York/America/New_York | = |
| 5Y | 263 | 263 | 302.8999938964844 | 302.8999938964844 | 1wk/1wk | America/New_York/America/New_York | = |
| MAX | 505 | 505 | 302.8999938964844 | 302.8999938964844 | 1mo/1mo | America/New_York/America/New_York | = |

## TMPV.NS

### Stats metrics (`/stats`)

| metric | Node | Python | diff |
|---|---|---|---|
| price | 266.65 | 266.65 | =  |
| change | 8.649994 | 8.649994 | =  |
| changePercent | 3.352711 | 3.352711 | =  |
| previousClose | 258 | 258.0 | =  |
| open | 257 | 257.0 | =  |
| dayHigh | 269.9 | 269.9 | =  |
| dayLow | 253.85 | 253.85 | =  |
| volume | 25494975 | 25494975 | =  |
| averageVolume | 10921960 | 10921960 | =  |
| marketCap | 982083895296 | 982083895296 | =  |
| yearHigh | 408 | 408.0 | =  |
| yearLow | 251.5 | 251.5 | =  |
| peTTM | null | null | ∅  |
| forwardPE | 7.14842 | 7.14842 | =  |
| epsTTM | -6.46 | -6.46 | =  |
| dividendYield | 1.13 | 1.13 | =  |
| dividendRate | 3 | 3.0 | =  |
| exDividendDate | 2026-06-19 | 2026-06-19 | =  |
| beta | 0.825 | 0.825 | =  |
| sharesOutstanding | 3683044911 | 3683044911 | =  |
| priceToBook | 0.93404084 | 0.93404084 | =  |
| ebitdaTTM | 173300006912 | 173300006912 | =  |
| revenueTTM | 3719100104704 | 3719100104704 | =  |
| _name_ | TATA MOTORS PASS VEH LTD | TATA MOTORS PASS VEH LTD | = |
| _currency_ | INR | INR | = |
| _financialCurrency_ | INR | INR | = |
| _exchange_ | NSE | NSE | = |
| _quoteType_ | EQUITY | EQUITY | = |
| _timezone_ | Asia/Kolkata | Asia/Kolkata | = |
| _marketState_ | CLOSED | CLOSED | = |

### Statements: income / annual

Periods: Node ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31', '2022-03-31'] · Python ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 37 · ≈ 0 · ≠ 0 · ∅ 4 (only non-identical rows listed)

### Statements: income / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30', '2025-06-30', '2025-03-31'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-09-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2025-06-30 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |
| 2025-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 44 · ≈ 0 · ≠ 0 · ∅ 8 (only non-identical rows listed)

### Statements: balance / annual

Periods: Node ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31', '2022-03-31'] · Python ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-03-31 | _period_ | empty padding row (1 values) | omitted | ∅ explained (E1) |

Fields compared: = 48 · ≈ 0 · ≠ 0 · ∅ 1 (only non-identical rows listed)

### Statements: balance / quarterly

Periods: Node ['2026-09-30', '2026-03-31', '2025-09-30', '2025-03-31'] · Python ['2026-09-30', '2026-03-31', '2025-09-30', '2025-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 48 · ≈ 0 · ≠ 0 · ∅ 0 (only non-identical rows listed)

### Statements: cashflow / annual

Periods: Node ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31', '2022-03-31'] · Python ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2026-03-31 | commonStockRepurchased | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |
| 2024-03-31 | commonStockRepurchased | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |
| 2023-03-31 | dividendsPaid | null | 0.0 | ≠ explained (E2): Python keeps a reported 0 |
| 2022-03-31 | _period_ | empty padding row (1 values) | omitted | ∅ explained (E1) |

Fields compared: = 20 · ≈ 0 · ≠ 3 · ∅ 2 (only non-identical rows listed)

### Statements: cashflow / quarterly

Node status `unavailable`, Python status `unavailable` (same)

### About (`/about`)

| field | Node | Python | diff |
|---|---|---|---|
| symbol | TMPV.NS | TMPV.NS | =  |
| name | Tata Motors Passenger Vehicles Limited | Tata Motors Passenger Vehicles Limited | =  |
| description | Tata Motors Passenger Vehicles Limited … | Tata Motors Passenger Vehicles Limited … | =  |
| sector | Consumer Cyclical | Consumer Cyclical | =  |
| industry | Auto Manufacturers | Auto Manufacturers | =  |
| website | https://www.tatamotors.com | https://www.tatamotors.com | =  |
| country | India | India | =  |
| city | Mumbai | Mumbai | =  |
| state | null | null | ∅  |
| address | Ahura Centre, Mumbai, 400 093, India | Ahura Centre, Mumbai, 400 093, India | =  |
| phone | 91 22 6240 7101 | 91 22 6240 7101 | =  |
| employees | 60332 | 60332 | =  |
| ceo | Mr. Shailesh  Chandra | Mr. Shailesh  Chandra | =  |
| officers | ["Mr. Shailesh  Chandra", "Mr. Dhiman  … | ["Mr. Shailesh  Chandra", "Mr. Dhiman  … | =  |
| exchange | NSE | NSE | =  |
| currency | INR | INR | =  |
| quoteType | EQUITY | EQUITY | =  |
| marketCap | 982083895296 | 982083895296 | =  |

### Chart (`/chart`)

| range | points Node | points Python | last close Node | last close Python | interval | timezone | diff |
|---|---|---|---|---|---|---|---|
| 1D | 76 | 76 | 266.6499938964844 | 266.6499938964844 | 5m/5m | Asia/Kolkata/Asia/Kolkata | = |
| 5D | 126 | 126 | 266.6499938964844 | 266.6499938964844 | 15m/15m | Asia/Kolkata/Asia/Kolkata | = |
| 1M | 21 | 21 | 258 | 258.0 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| 6M | 124 | 124 | 258 | 258.0 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| YTD | 232 | 232 | 258 | 258.0 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| 1Y | 246 | 246 | 258 | 258.0 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| 5Y | 263 | 263 | 266.6499938964844 | 266.6499938964844 | 1wk/1wk | Asia/Kolkata/Asia/Kolkata | = |
| MAX | 433 | 433 | 266.6499938964844 | 266.6499938964844 | 1mo/1mo | Asia/Kolkata/Asia/Kolkata | = |

## RELIANCE.NS

### Stats metrics (`/stats`)

| metric | Node | Python | diff |
|---|---|---|---|
| price | 1284.7 | 1284.7 | =  |
| change | 5.8999023 | 5.8999023 | =  |
| changePercent | 0.4613624 | 0.4613624 | =  |
| previousClose | 1278.8 | 1278.8 | =  |
| open | 1274 | 1274.0 | =  |
| dayHigh | 1291 | 1291.0 | =  |
| dayLow | 1269 | 1269.0 | =  |
| volume | 13572546 | 13572546 | =  |
| averageVolume | 17225562 | 17225562 | =  |
| marketCap | 17385166733312 | 17385166733312 | =  |
| yearHigh | 1611.8 | 1611.8 | =  |
| yearLow | 1152.2 | 1152.2 | =  |
| peTTM | 21.269867 | 21.269867 | =  |
| forwardPE | 17.523863 | 17.523863 | =  |
| epsTTM | 60.4 | 60.4 | =  |
| dividendYield | 0.47000000000000003 | 0.47000000000000003 | =  |
| dividendRate | 6 | 6.0 | =  |
| exDividendDate | 2026-06-05 | 2026-06-05 | =  |
| beta | 0.147 | 0.147 | =  |
| sharesOutstanding | 13532472634 | 13532472634 | =  |
| priceToBook | 1.8407658 | 1.8407658 | =  |
| ebitdaTTM | 1868889980928 | 1868889980928 | =  |
| revenueTTM | 11990330245120 | 11990330245120 | =  |
| _name_ | RELIANCE INDUSTRIES LTD | RELIANCE INDUSTRIES LTD | = |
| _currency_ | INR | INR | = |
| _financialCurrency_ | INR | INR | = |
| _exchange_ | NSE | NSE | = |
| _quoteType_ | EQUITY | EQUITY | = |
| _timezone_ | Asia/Kolkata | Asia/Kolkata | = |
| _marketState_ | CLOSED | CLOSED | = |

### Statements: income / annual

Periods: Node ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31', '2022-03-31'] · Python ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 35 · ≈ 0 · ≠ 0 · ∅ 6 (only non-identical rows listed)

### Statements: income / quarterly

Periods: Node ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-06-30'] · Python ['2026-09-30', '2026-06-30', '2026-03-31', '2025-12-31', '2025-06-30']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 39 · ≈ 0 · ≠ 0 · ∅ 11 (only non-identical rows listed)

### Statements: balance / annual

Periods: Node ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31'] · Python ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 48 · ≈ 0 · ≠ 0 · ∅ 0 (only non-identical rows listed)

### Statements: balance / quarterly

Periods: Node ['2026-09-30', '2026-03-31', '2025-09-30', '2025-03-31'] · Python ['2026-09-30', '2026-03-31', '2025-09-30', '2025-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 36 · ≈ 0 · ≠ 0 · ∅ 12 (only non-identical rows listed)

### Statements: cashflow / annual

Periods: Node ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31', '2022-03-31'] · Python ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|
| 2022-03-31 | _period_ | empty padding row (0 values) | omitted | ∅ explained (E1) |

Fields compared: = 20 · ≈ 0 · ≠ 0 · ∅ 5 (only non-identical rows listed)

### Statements: cashflow / quarterly

Node status `unavailable`, Python status `unavailable` (same)

### About (`/about`)

| field | Node | Python | diff |
|---|---|---|---|
| symbol | RELIANCE.NS | RELIANCE.NS | =  |
| name | Reliance Industries Limited | Reliance Industries Limited | =  |
| description | Reliance Industries Limited engages in … | Reliance Industries Limited engages in … | =  |
| sector | Energy | Energy | =  |
| industry | Oil & Gas Refining & Marketing | Oil & Gas Refining & Marketing | =  |
| website | https://www.ril.com | https://www.ril.com | =  |
| country | India | India | =  |
| city | Mumbai | Mumbai | =  |
| state | null | null | ∅  |
| address | Maker Chambers IV, Mumbai, 400021, India | Maker Chambers IV, Mumbai, 400021, India | =  |
| phone | 91 22 3555 5000 | 91 22 3555 5000 | =  |
| employees | 419911 | 419911 | =  |
| ceo | null | null | ∅  |
| officers | ["Mr. Mukesh Dhirubhai Ambani", "Mr. Ni… | ["Mr. Mukesh Dhirubhai Ambani", "Mr. Ni… | =  |
| exchange | NSE | NSE | =  |
| currency | INR | INR | =  |
| quoteType | EQUITY | EQUITY | =  |
| marketCap | 17385166733312 | 17385166733312 | =  |

### Chart (`/chart`)

| range | points Node | points Python | last close Node | last close Python | interval | timezone | diff |
|---|---|---|---|---|---|---|---|
| 1D | 76 | 76 | 1284.699951171875 | 1284.699951171875 | 5m/5m | Asia/Kolkata/Asia/Kolkata | = |
| 5D | 126 | 126 | 1284.699951171875 | 1284.699951171875 | 15m/15m | Asia/Kolkata/Asia/Kolkata | = |
| 1M | 21 | 21 | 1278.800048828125 | 1278.800048828125 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| 6M | 124 | 124 | 1278.800048828125 | 1278.800048828125 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| YTD | 232 | 232 | 1278.800048828125 | 1278.800048828125 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| 1Y | 246 | 246 | 1278.800048828125 | 1278.800048828125 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| 5Y | 263 | 263 | 1284.699951171875 | 1284.699951171875 | 1wk/1wk | Asia/Kolkata/Asia/Kolkata | = |
| MAX | 373 | 373 | 1284.699951171875 | 1284.699951171875 | 1mo/1mo | Asia/Kolkata/Asia/Kolkata | = |

## HDFCBANK.NS

### Stats metrics (`/stats`)

| metric | Node | Python | diff |
|---|---|---|---|
| price | 867.65 | 867.65 | =  |
| change | 13.650024 | 13.650024 | =  |
| changePercent | 1.5983635 | 1.5983635 | =  |
| previousClose | 854 | 854.0 | =  |
| open | 849 | 849.0 | =  |
| dayHigh | 874 | 874.0 | =  |
| dayLow | 848 | 848.0 | =  |
| volume | 26261620 | 26261620 | =  |
| averageVolume | 34742318 | 34742318 | =  |
| marketCap | 13392091807744 | 13392091807744 | =  |
| yearHigh | 1006.4 | 1006.4 | =  |
| yearLow | 669.2 | 669.2 | =  |
| peTTM | 19.268267 | 19.268267 | =  |
| forwardPE | 14.145792 | 14.145792 | =  |
| epsTTM | 45.03 | 45.03 | =  |
| dividendYield | 1.5 | 1.5 | =  |
| dividendRate | 13 | 13.0 | =  |
| exDividendDate | 2026-06-19 | 2026-06-19 | =  |
| beta | 0.343 | 0.343 | =  |
| sharesOutstanding | 15434900288 | 15434900288 | =  |
| priceToBook | 2.197478 | 2.197478 | =  |
| ebitdaTTM | null | null | ∅  |
| revenueTTM | 3019087282176 | 3019087282176 | =  |
| _name_ | HDFC BANK LTD | HDFC BANK LTD | = |
| _currency_ | INR | INR | = |
| _financialCurrency_ | INR | INR | = |
| _exchange_ | NSE | NSE | = |
| _quoteType_ | EQUITY | EQUITY | = |
| _timezone_ | Asia/Kolkata | Asia/Kolkata | = |
| _marketState_ | CLOSED | CLOSED | = |

### Statements: income / annual

Periods: Node ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31'] · Python ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 20 · ≈ 0 · ≠ 0 · ∅ 20 (only non-identical rows listed)

### Statements: income / quarterly

Periods: Node ['2025-06-30', '2025-03-31'] · Python ['2025-06-30', '2025-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 8 · ≈ 0 · ≠ 0 · ∅ 12 (only non-identical rows listed)

### Statements: balance / annual

Periods: Node ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31'] · Python ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 36 · ≈ 0 · ≠ 0 · ∅ 12 (only non-identical rows listed)

### Statements: balance / quarterly

Periods: Node ['2026-03-31', '2025-09-30', '2025-06-30', '2025-03-31'] · Python ['2026-03-31', '2025-09-30', '2025-06-30', '2025-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 33 · ≈ 0 · ≠ 0 · ∅ 15 (only non-identical rows listed)

### Statements: cashflow / annual

Periods: Node ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31'] · Python ['2026-03-31', '2025-03-31', '2024-03-31', '2023-03-31']

| periodEnd | field | Node | Python | diff |
|---|---|---|---|---|

Fields compared: = 21 · ≈ 0 · ≠ 0 · ∅ 3 (only non-identical rows listed)

### Statements: cashflow / quarterly

Node status `unavailable`, Python status `unavailable` (same)

### About (`/about`)

| field | Node | Python | diff |
|---|---|---|---|
| symbol | HDFCBANK.NS | HDFCBANK.NS | =  |
| name | HDFC Bank Limited | HDFC Bank Limited | =  |
| description | HDFC Bank Limited provides banking and … | HDFC Bank Limited provides banking and … | =  |
| sector | Financial Services | Financial Services | =  |
| industry | Banks - Regional | Banks - Regional | =  |
| website | https://www.hdfc.bank.in | https://www.hdfc.bank.in | =  |
| country | India | India | =  |
| city | Mumbai | Mumbai | =  |
| state | null | null | ∅  |
| address | HDFC Bank House, Mumbai, 400018, India | HDFC Bank House, Mumbai, 400018, India | =  |
| phone | 91 22 6652 1000 | 91 22 6652 1000 | =  |
| employees | 210109 | 210109 | =  |
| ceo | Mr. Anup  Bagchi B.Tech, PGDM | Mr. Anup  Bagchi B.Tech, PGDM | =  |
| officers | ["Mr. Kaizad Maneck Bharucha", "Mr. Ved… | ["Mr. Kaizad Maneck Bharucha", "Mr. Ved… | =  |
| exchange | NSE | NSE | =  |
| currency | INR | INR | =  |
| quoteType | EQUITY | EQUITY | =  |
| marketCap | 13392091807744 | 13392091807744 | =  |

### Chart (`/chart`)

| range | points Node | points Python | last close Node | last close Python | interval | timezone | diff |
|---|---|---|---|---|---|---|---|
| 1D | 76 | 76 | 867.6500244140625 | 867.6500244140625 | 5m/5m | Asia/Kolkata/Asia/Kolkata | = |
| 5D | 126 | 126 | 867.6500244140625 | 867.6500244140625 | 15m/15m | Asia/Kolkata/Asia/Kolkata | = |
| 1M | 21 | 21 | 854 | 854.0 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| 6M | 124 | 124 | 854 | 854.0 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| YTD | 232 | 232 | 854 | 854.0 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| 1Y | 246 | 246 | 854 | 854.0 | 1d/1d | Asia/Kolkata/Asia/Kolkata | = |
| 5Y | 263 | 263 | 867.6500244140625 | 867.6500244140625 | 1wk/1wk | Asia/Kolkata/Asia/Kolkata | = |
| MAX | 373 | 373 | 867.6500244140625 | 867.6500244140625 | 1mo/1mo | Asia/Kolkata/Asia/Kolkata | = |

## Search

| query | Node results | Python results | same order | hints |
|---|---|---|---|---|
| apple |  | AAPL, APLE | NO | same |
| tata | TCS.NS, TATASTEEL.NS, TMPV.NS, TATAELXSI.NS, TMCV.NS | TCS.NS, TATASTEEL.NS, TMPV.NS, TATAELXSI.NS, TMCV.NS | yes | same |
| spy | SPY, SPYM, SPYI | SPY, SPYM, SPYI | yes | same |
| reliance | RELIANCE.NS, RS, XGPU, RPOWER.NS, RIGD.IL | RELIANCE.NS, RS, XGPU, RPOWER.NS, RIGD.IL | yes | same |
| hdfc | HDB, HDFCBANK.NS, HDFCLIFE.NS, HDFCSILVER.NS, HDFCGOLD.NS | HDB, HDFCBANK.NS, HDFCLIFE.NS, HDFCSILVER.NS, HDFCGOLD.NS | yes | same |