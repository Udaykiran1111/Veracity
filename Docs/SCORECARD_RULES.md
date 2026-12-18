# VERACITY rule scorecard — v1.0 (approved)

> **Status: v1.0 approved by owner (decisions below); thresholds are changeable in the config.** Subtitle shown with every verdict: *Rule-based score on historical data*. The scorecard is decision support, **not financial advice**, and it makes **no price predictions or price targets**.
>
> This file is generated from `backend/app/data/rules.config.json` (`python scripts/gen_scorecard_doc.py`). To change a threshold, edit the config and regenerate; the tests read the same file.

## 1. What it does

For one company it reads the **evidence items** (built in `backend/app/evidence`, ids like `profitability.net_margin`), scores each of 20 rules as **+1 (positive) / 0 (neutral) / −1 (negative)**, combines them into one score between −1 and +1, and maps that to **BUY / HOLD / AVOID / INSUFFICIENT DATA** with a **confidence** that is built from data completeness and rule agreement. It is deterministic: same evidence in, same verdict out. No AI is involved in the verdict. Text (news, user input) never reaches it; only numbers do.

All thresholds are **ratios or percentages** (or a sign test). There are no absolute dollar or rupee amounts, so the same rule applies to AAPL and RELIANCE.NS.

## 2. Rule bands

- **higher is better**: signal **+1** if value ≥ *positive*; **−1** if value < *negative*; otherwise 0.
- **lower is better**: signal **+1** if value ≤ *positive*; **−1** if value > *negative*; otherwise 0.
- A threshold of *never* disables that side (P0 can never score +1).
- If the evidence is missing (`unavailable`), `not_meaningful`, or `not_comparable`, the rule has **no signal** and does not vote; it lowers *completeness* (see §4). If the evidence is `not_applicable` (e.g. EBITDA for a bank) the rule is **removed from the scorecard** and does *not* lower completeness.

## 3. The rules (every rule, exact thresholds)

| ID | Category | Rule | Evidence id | Direction | +1 when | 0 when | −1 when | Weight in category | Unit |
|---|---|---|---|---|---|---|---|---|---|
| V1 | valuation | P/E relative to industry peers | `valuation.pe_vs_peers` | lower is better | value ≤ 0.8 | 0.8 < value ≤ 1.25 | value > 1.25 | 1 | ratio (1.0 = peer median) |
| V2 | valuation | P/E (absolute, wide band) | `valuation.pe_ttm` | lower is better | value ≤ 15 | 15 < value ≤ 35 | value > 35 | 0.5 | ratio |
| V3 | valuation | Free-cash-flow yield (TTM FCF / market cap) | `valuation.fcf_yield` | higher is better | value ≥ 5 | 2 ≤ value < 5 | value < 2 | 1 | percent |
| P0 | profitability | Trailing earnings per share is positive | `valuation.eps_ttm` | higher is better | never | otherwise | value < 0 | 1 | sign test (EPS < 0) |
| P1 | profitability | Net profit margin (TTM) | `profitability.net_margin` | higher is better | value ≥ 15 | 5 ≤ value < 15 | value < 5 | 1 | percent |
| P2 | profitability | Return on equity (TTM) | `profitability.roe` | higher is better | value ≥ 15 | 8 ≤ value < 15 | value < 8 | 1 | percent |
| P3 | profitability | Operating margin change vs previous fiscal year | `profitability.operating_margin_change_pp` | higher is better | value ≥ 1 | -2 ≤ value < 1 | value < -2 | 0.5 | percentage points |
| G1 | growth | Revenue growth, latest fiscal year vs previous | `growth.revenue_yoy` | higher is better | value ≥ 8 | 0 ≤ value < 8 | value < 0 | 1 | percent |
| G2 | growth | Net income growth, latest fiscal year vs previous | `growth.net_income_yoy` | higher is better | value ≥ 10 | -10 ≤ value < 10 | value < -10 | 1 | percent |
| G3 | growth | Revenue CAGR over 3 fiscal years | `growth.revenue_cagr_3y` | higher is better | value ≥ 8 | 0 ≤ value < 8 | value < 0 | 0.5 | percent |
| L1 | leverage | Net debt / EBITDA | `leverage.net_debt_to_ebitda` | lower is better | value ≤ 1 | 1 < value ≤ 3 | value > 3 | 1 | ratio |
| L2 | leverage | Debt / equity | `leverage.debt_to_equity` | lower is better | value ≤ 0.5 | 0.5 < value ≤ 1.5 | value > 1.5 | 0.5 | ratio |
| L3 | leverage | Interest coverage (operating income / interest expense) | `leverage.interest_coverage` | higher is better | value ≥ 5 | 2 ≤ value < 5 | value < 2 | 1 | ratio |
| Q1 | liquidity | Current ratio | `liquidity.current_ratio` | higher is better | value ≥ 1.5 | 0.8 ≤ value < 1.5 | value < 0.8 | 1 | ratio |
| Q2 | liquidity | Cash / total debt | `liquidity.cash_to_debt` | higher is better | value ≥ 1 | 0.3 ≤ value < 1 | value < 0.3 | 0.5 | ratio |
| C1 | cashflow | Free-cash-flow margin | `cashflow.fcf_margin` | higher is better | value ≥ 10 | 0 ≤ value < 10 | value < 0 | 1 | percent |
| C2 | cashflow | Cash conversion (operating cash flow / net income) | `cashflow.cash_conversion` | higher is better | value ≥ 1 | 0.7 ≤ value < 1 | value < 0.7 | 1 | ratio |
| M1 | Price trend (descriptive) | Price vs 200-day average | `momentum.price_vs_sma200_pct` | higher is better | value ≥ 5 | -5 ≤ value < 5 | value < -5 | 1 | percent |
| M2 | Price trend (descriptive) | Price return, last 12 months | `momentum.return_12m` | higher is better | value ≥ 10 | -10 ≤ value < 10 | value < -10 | 0.5 | percent |
| N1 | news | Headline tone | `news.tone` | higher is better | value ≥ 0.25 | -0.25 ≤ value < 0.25 | value < -0.25 | 1 | score -1..+1 |

### Why these numbers

- **V1 P/E relative to industry peers** — Same-industry comparison removes sector effects. 20% below the median is a meaningful discount; 25% above is a meaningful premium. Only used when peers match at industry level.
- **V2 P/E (absolute, wide band)** — A coarse sanity check independent of peers. Wide band because acceptable P/E differs by sector and rates; half weight so it cannot dominate. Negative earnings make P/E not meaningful, so the rule is skipped (profitability rules cover losses).
- **V3 Free-cash-flow yield (TTM FCF / market cap)** — Cash the business generates per unit of price. 5% beats long-run bond-like yields comfortably; below 2% (or negative) leaves little cash return for the price paid.
- **P0 Trailing earnings per share is positive** — A sign test, not an amount: a loss-making company scores -1 here regardless of currency. Cannot score +1 (being profitable is the baseline, rewarded by margin and ROE rules).
- **P1 Net profit margin (TTM)** — 15%+ net margin is high among listed companies in most sectors; below 5% leaves little buffer against cost shocks.
- **P2 Return on equity (TTM)** — 15% is the common 'quality' line; below 8% is roughly a cost-of-equity level, i.e. not clearly creating value.
- **P3 Operating margin change vs previous fiscal year** — Direction of profitability. +1 pp is a real improvement; losing 2 pp is a clear deterioration (asymmetric: erosion is penalised faster).
- **G1 Revenue growth, latest fiscal year vs previous** — 8%+ beats typical nominal GDP growth; shrinking revenue is negative.
- **G2 Net income growth, latest fiscal year vs previous** — Earnings are noisier than revenue, so the neutral band is wider (+/-10%).
- **G3 Revenue CAGR over 3 fiscal years** — Smooths one-off years; half weight because it overlaps G1.
- **L1 Net debt / EBITDA** — Years of EBITDA needed to repay net debt. At or below 1x is comfortable (net cash scores here too); above 3x is the usual lenders' caution line. Not applicable to banks/insurers; EBITDA <= 0 is not_meaningful and skipped.
- **L2 Debt / equity** — Balance-sheet gearing. Half weight: buybacks can shrink equity and distort the ratio for strong companies.
- **L3 Interest coverage (operating income / interest expense)** — 5x covers interest comfortably; below 2x leaves little room if earnings dip.
- **Q1 Current ratio** — 1.0 is the textbook line, but cash-rich large caps routinely run below 1.0 by design, so concern starts at 0.8.
- **Q2 Cash / total debt** — Cash covering all debt (>=1.0) is a strong position; under 0.3 relies on refinancing.
- **C1 Free-cash-flow margin** — Share of revenue left as free cash. 10%+ is strong; negative means the business consumes cash after investment.
- **C2 Cash conversion (operating cash flow / net income)** — Profits that arrive as cash (>=1.0) are higher quality; below 0.7 suggests accruals or working-capital drag.
- **M1 Price vs 200-day average** — Describes the past trend only (not a forecast). +/-5% band avoids flipping on noise.
- **M2 Price return, last 12 months** — Longer trend context, half weight. Excludes dividends.
- **N1 Headline tone** — Crude keyword count of recent headlines (needs >= 5). The whole news category carries only 5% of the total weight.

## 4. How rules combine

1. **Category score** = weighted mean of the signals of the rules that have data in that category (weights = the "Weight in category" column). A category with no usable rule has no score.
2. **Category weights** (renormalised over the categories that have a score):

| Category | Weight | Rules |
|---|---|---|
| valuation | 25% | V1, V2, V3 |
| profitability | 20% | P0, P1, P2, P3 |
| growth | 15% | G1, G2, G3 |
| cashflow | 15% | C1, C2 |
| leverage | 10% | L1, L2, L3 |
| liquidity | 5% | Q1, Q2 |
| Price trend (descriptive) | 5% | M1, M2 |
| news | 5% | N1 |

- **valuation**: What you pay matters most; split over three rules so no single multiple dominates. 25%.
- **profitability**: Whether the business earns money is the foundation; 20%.
- **growth**: Growth matters but is volatile and backward-looking; 15%.
- **leverage**: Debt amplifies bad years; 10% (the single biggest cause of permanent loss, but already partly captured by cash-flow and profitability).
- **liquidity**: Short-term solvency; only 5% because large cash-rich companies run low current ratios by design.
- **cashflow**: Profit that turns into cash; 15%.
- **momentum**: Shown as "Price trend (descriptive)": it describes the past trend, not a forecast; only 5% so price action never overrides fundamentals.
- **news**: Noisy keyword signal; 5%.

3. **Overall score** = Σ(category weight × category score) / Σ(category weights of scored categories) → between −1 and +1.
4. **Verdict**
   - **INSUFFICIENT DATA** if *completeness* < 50%, **or** fewer than 4 categories have a score, **or** profitability has no score.
   - Otherwise **BUY** if score ≥ **+0.35**, **AVOID** if score ≤ **-0.25**, else **HOLD**.
   - **BUY guards** (a BUY is downgraded to HOLD, and the note says why): a *veto* if profitability, cashflow or leverage scored ≤ -0.5; and BUY needs completeness ≥ 60%.
   - Why asymmetric (+0.35 vs -0.25): recommending to buy should need clearer evidence than flagging caution. With signals in {−1, 0, +1}, +0.35 needs roughly a third of the weight clearly positive with the rest neutral, or more if some rules are negative.
5. **Confidence** = *completeness* × *agreement* (shown with both parts):
   - *completeness* = share of the scorecard's weight (applicable rules only) that has data.
   - *agreement* — with P = weight of rules scoring +1, N = weight scoring −1, Z = weight scoring 0:
     for **BUY / AVOID**, agreement = |P − N| / (P + N), i.e. among the rules that take a side, the net share that points the same way (1.0 = nobody disagrees);
     for **HOLD**, agreement = (Z + |P − N|) / (P + N + Z): neutral rules agree with "hold", while strong +1 and −1 rules cancelling each other mean the rules conflict (low agreement).
   - Label: **High** needs confidence ≥ 0.65 **and** completeness ≥ 0.8; **Medium** ≥ 0.4; else **Low**. INSUFFICIENT DATA has no confidence number.

## 5. Special cases (how the rules cope)

| Case | What happens |
|---|---|
| **Negative or zero earnings** | P/E is `not_meaningful`, so V1 and V2 do not vote (we never invent a P/E). P0 (EPS < 0), P1 (net margin) and P2 (ROE) score −1, so profitability is strongly negative. The company cannot get BUY. |
| **Banks, insurers, financial firms** | Detected from sector "Financial Services" or an industry containing bank/insurance/credit/capital markets etc. EBITDA, net debt, debt/equity, interest coverage, current and quick ratio are `not_applicable`: L1–L3, Q1, Q2 are removed and do **not** reduce completeness. |
| **Demergers / discontinued operations (e.g. the Tata Motors split, TMPV.NS)** | If the statements show discontinued operations in the last two fiscal years (or revenue jumps ×2.5 / falls below ×0.4 in a year), year-on-year growth and margin-change figures are `not_comparable`: G1, G2, G3, P3 do not vote and a caveat is attached. Level figures (revenue, margins TTM) still count. Annual EPS is not derived in this case. |
| **Statement currency ≠ price currency** (e.g. INFY.NS: statements in USD, price in INR) | Cross-currency ratios (FCF yield) are `not_comparable`. Ratios inside one statement (margins, growth, debt/equity) are unaffected. No currency conversion is ever done. |
| **Peers matched only by sector** | The peer P/E comparison (V1) is skipped (not_comparable) because a sector-level peer set is misleading; V2 (absolute P/E) still applies. |
| **Short price history** | 200-day and 12-month momentum rules do not vote. |
| **Fewer than 5 usable headlines** | N1 does not vote. Listing pages and quote pages returned by web search are not counted as headlines. |
| **Third-party forecasts** | Analyst price targets and rating counts are **not** evidence. Headlines quoting price targets or forecasts are ignored by the tone score. Provider forward P/E and PEG appear as context evidence but no rule uses them. |

## 6. What the scorecard does not do

- No price predictions, targets, fair value or expected returns.
- No use of analyst ratings or targets.
- No text understanding: the news rule is a keyword count over headlines and carries 5% of the total weight.
- Not personalised: nothing about your goals, horizon, taxes or risk tolerance.
- Past data only (statements, trailing ratios, price history). A BUY/HOLD/AVOID here describes how the *historical numbers* score against these rules, not what will happen.

## 7. Worked example (illustrative fixture company, **not a real company**)

Overall score **0.37**, verdict **BUY**, confidence **0.98 (High)** = completeness 0.98 × agreement 1.

| ID | Rule | Value | Signal | Effective weight |
|---|---|---|---|---|
| V1 | P/E relative to industry peers | 1.095 | 0 | 0.1 |
| V2 | P/E (absolute, wide band) | 23 | 0 | 0.05 |
| V3 | Free-cash-flow yield (TTM FCF / market cap) | 3.96 | 0 | 0.1 |
| P0 | Trailing earnings per share is positive | 6.5 | 0 | 0.0571 |
| P1 | Net profit margin (TTM) | 26 | +1 | 0.0571 |
| P2 | Return on equity (TTM) | 150 | +1 | 0.0571 |
| P3 | Operating margin change vs previous fiscal year | 0 | 0 | 0.0286 |
| G1 | Revenue growth, latest fiscal year vs previous | 4.35 | 0 | 0.06 |
| G2 | Net income growth, latest fiscal year vs previous | 5.08 | 0 | 0.06 |
| G3 | Revenue CAGR over 3 fiscal years | 4.55 | 0 | 0.03 |
| L1 | Net debt / EBITDA | 0.286 | +1 | 0.04 |
| L2 | Debt / equity | 1.429 | 0 | 0.02 |
| L3 | Interest coverage (operating income / interest expense) | 48 | +1 | 0.04 |
| Q1 | Current ratio | 1.2 | 0 | 0.0333 |
| Q2 | Cash / total debt | 0.6 | 0 | 0.0167 |
| C1 | Free-cash-flow margin | 20.83 | +1 | 0.075 |
| C2 | Cash conversion (operating cash flow / net income) | 0.887 | 0 | 0.075 |
| M1 | Price vs 200-day average | 15.09 | +1 | 0.0333 |
| M2 | Price return, last 12 months | - | unavailable | 0.0167 |
| N1 | Headline tone | 0.5 | +1 | 0.05 |

(Effective weight = category weight × the rule's share of its category; they add up to 1.)

## 8. Owner decisions applied (v1.0, delegated overnight 2026-12-12)

1. Verdict cut-offs kept: BUY ≥ +0.35, AVOID ≤ -0.25.
2. Category weights: valuation 25, profitability 20, growth 15, cash flow 15, leverage 10, liquidity 5, price trend 5, news 5.
3. V2 absolute P/E kept at its low weight (0.5). No sector-specific thresholds in v1.
4. Peer P/E is skipped for sector-only peer sets (acceptable).
5. "Momentum" is shown everywhere as **Price trend (descriptive)** with the note "describes the past trend, not a forecast".
6. Wording kept: BUY / HOLD / AVOID / INSUFFICIENT DATA, subtitle "Rule-based score on historical data", disclaimer always visible.
7. Confidence "High" requires confidence ≥ 0.65 AND completeness ≥ 0.8.

Thresholds remain editable in `backend/app/data/rules.config.json`.

## 9. Known limitations

- Statement data comes from Yahoo Finance only; some companies (especially Indian) have missing quarters or fields. Missing data lowers confidence, it is never filled in.
- Period EPS and EBITDA are sometimes derived or normalised (labelled in the evidence), and annual EPS is an approximation (period-end shares).
- Peer sets come from our constituent lists (Nifty 100, S&P 500); companies outside them get no peer comparison.
- No sector-specific thresholds in v1: banks, capital-light and capital-heavy businesses are judged with the same generic bands (banks only skip the rules that do not apply).
- Thresholds were chosen from general financial-analysis conventions, **not** back-tested. They are proposals for your review.
