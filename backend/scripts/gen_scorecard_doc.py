"""Generates Docs/SCORECARD_RULES.md from app/data/rules.config.json so the document and the code cannot drift apart.
    python scripts/gen_scorecard_doc.py            (from backend/, with the venv active)
The worked example uses the illustrative fixture company from tests/fixtures.py (not a real company)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.evidence.build import build_evidence  # noqa: E402
from app.scorecard.scorecard import DEFAULT_RULES as cfg, evaluate  # noqa: E402
from app.util import js_num_str as num  # noqa: E402
from tests.fixtures import mk_input  # noqa: E402


def plus(r):
    return "never" if r["positive"] is None else f"value ≥ {num(r['positive'])}" if r["direction"] == "higher_is_better" else f"value ≤ {num(r['positive'])}"


def minus(r):
    return "never" if r["negative"] is None else f"value < {num(r['negative'])}" if r["direction"] == "higher_is_better" else f"value > {num(r['negative'])}"


def neutral(r):
    if r["positive"] is None or r["negative"] is None:
        return "otherwise"
    return f"{num(r['negative'])} ≤ value < {num(r['positive'])}" if r["direction"] == "higher_is_better" else f"{num(r['positive'])} < value ≤ {num(r['negative'])}"


def lab(c):
    return (cfg.get("categoryLabels") or {}).get(c) or c


cat_rows = "\n".join(f"| {lab(c)} | {round(w * 100)}% | {', '.join(r['id'] for r in cfg['rules'] if r['category'] == c)} |" for c, w in cfg["categoryWeights"].items())
WHY_CAT = {
    "valuation": "What you pay matters most; split over three rules so no single multiple dominates. 25%.",
    "profitability": "Whether the business earns money is the foundation; 20%.",
    "growth": "Growth matters but is volatile and backward-looking; 15%.",
    "leverage": "Debt amplifies bad years; 10% (the single biggest cause of permanent loss, but already partly captured by cash-flow and profitability).",
    "liquidity": "Short-term solvency; only 5% because large cash-rich companies run low current ratios by design.",
    "cashflow": "Profit that turns into cash; 15%.",
    "momentum": 'Shown as "Price trend (descriptive)": it describes the past trend, not a forecast; only 5% so price action never overrides fundamentals.',
    "news": "Noisy keyword signal; 5%.",
}
why_cat_lines = "\n".join(f"- **{c}**: {t}" for c, t in WHY_CAT.items())
rule_rows = "\n".join(
    f"| {r['id']} | {lab(r['category'])} | {r['label']} | `{r['evidenceId']}` | {'higher is better' if r['direction'] == 'higher_is_better' else 'lower is better'} | {plus(r)} | {neutral(r)} | {minus(r)} | {num(r['weight'])} | {r['unit']} |"
    for r in cfg["rules"])
why_rows = "\n".join(f"- **{r['id']} {r['label']}** — {r['why']}" for r in cfg["rules"])
ex = evaluate(build_evidence(mk_input()))
ex_rows = "\n".join(
    f"| {r['id']} | {r['label']} | {'-' if r['value'] is None else num(r['value'])} | {r['band'] if r['signal'] is None else ('+1' if r['signal'] > 0 else '−1' if r['signal'] < 0 else '0')} | {num(r['effectiveWeight'])} |"
    for r in ex["rules"])
v = cfg["verdict"]

md = f"""# VERACITY rule scorecard — v{cfg['version']} (approved)

> **Status: {cfg['status']}.** Subtitle shown with every verdict: *{cfg['subtitle']}*. The scorecard is decision support, **not financial advice**, and it makes **no price predictions or price targets**.
>
> This file is generated from `backend/app/data/rules.config.json` (`python scripts/gen_scorecard_doc.py`). To change a threshold, edit the config and regenerate; the tests read the same file.

## 1. What it does

For one company it reads the **evidence items** (built in `backend/app/evidence`, ids like `profitability.net_margin`), scores each of {len(cfg['rules'])} rules as **+1 (positive) / 0 (neutral) / −1 (negative)**, combines them into one score between −1 and +1, and maps that to **BUY / HOLD / AVOID / INSUFFICIENT DATA** with a **confidence** that is built from data completeness and rule agreement. It is deterministic: same evidence in, same verdict out. No AI is involved in the verdict. Text (news, user input) never reaches it; only numbers do.

All thresholds are **ratios or percentages** (or a sign test). There are no absolute dollar or rupee amounts, so the same rule applies to AAPL and RELIANCE.NS.

## 2. Rule bands

- **higher is better**: signal **+1** if value ≥ *positive*; **−1** if value < *negative*; otherwise 0.
- **lower is better**: signal **+1** if value ≤ *positive*; **−1** if value > *negative*; otherwise 0.
- A threshold of *never* disables that side (P0 can never score +1).
- If the evidence is missing (`unavailable`), `not_meaningful`, or `not_comparable`, the rule has **no signal** and does not vote; it lowers *completeness* (see §4). If the evidence is `not_applicable` (e.g. EBITDA for a bank) the rule is **removed from the scorecard** and does *not* lower completeness.

## 3. The rules (every rule, exact thresholds)

| ID | Category | Rule | Evidence id | Direction | +1 when | 0 when | −1 when | Weight in category | Unit |
|---|---|---|---|---|---|---|---|---|---|
{rule_rows}

### Why these numbers

{why_rows}

## 4. How rules combine

1. **Category score** = weighted mean of the signals of the rules that have data in that category (weights = the "Weight in category" column). A category with no usable rule has no score.
2. **Category weights** (renormalised over the categories that have a score):

| Category | Weight | Rules |
|---|---|---|
{cat_rows}

{why_cat_lines}

3. **Overall score** = Σ(category weight × category score) / Σ(category weights of scored categories) → between −1 and +1.
4. **Verdict**
   - **INSUFFICIENT DATA** if *completeness* < {num(v['minCompleteness'] * 100)}%, **or** fewer than {num(v['minCategories'])} categories have a score, **or** profitability has no score.
   - Otherwise **BUY** if score ≥ **+{num(v['buyAtLeast'])}**, **AVOID** if score ≤ **{num(v['avoidAtMost'])}**, else **HOLD**.
   - **BUY guards** (a BUY is downgraded to HOLD, and the note says why): a *veto* if profitability, cashflow or leverage scored ≤ {num(v['buyVeto']['categoryScoreAtMost'])}; and BUY needs completeness ≥ {num(v['buyMinCompleteness'] * 100)}%.
   - Why asymmetric (+{num(v['buyAtLeast'])} vs {num(v['avoidAtMost'])}): recommending to buy should need clearer evidence than flagging caution. With signals in {{−1, 0, +1}}, +{num(v['buyAtLeast'])} needs roughly a third of the weight clearly positive with the rest neutral, or more if some rules are negative.
5. **Confidence** = *completeness* × *agreement* (shown with both parts):
   - *completeness* = share of the scorecard's weight (applicable rules only) that has data.
   - *agreement* — with P = weight of rules scoring +1, N = weight scoring −1, Z = weight scoring 0:
     for **BUY / AVOID**, agreement = |P − N| / (P + N), i.e. among the rules that take a side, the net share that points the same way (1.0 = nobody disagrees);
     for **HOLD**, agreement = (Z + |P − N|) / (P + N + Z): neutral rules agree with "hold", while strong +1 and −1 rules cancelling each other mean the rules conflict (low agreement).
   - Label: **High** needs confidence ≥ {num(v['confidenceLabels']['high'])} **and** completeness ≥ {num(v['confidenceLabels']['highMinCompleteness'])}; **Medium** ≥ {num(v['confidenceLabels']['medium'])}; else **Low**. INSUFFICIENT DATA has no confidence number.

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

Overall score **{num(ex['score'])}**, verdict **{ex['verdict']}**, confidence **{num(ex['confidence']['value'])} ({ex['confidence']['label']})** = completeness {num(ex['confidence']['completeness'])} × agreement {num(ex['confidence']['agreement'])}.

| ID | Rule | Value | Signal | Effective weight |
|---|---|---|---|---|
{ex_rows}

(Effective weight = category weight × the rule's share of its category; they add up to 1.)

## 8. Owner decisions applied (v1.0, delegated overnight 2026-12-12)

1. Verdict cut-offs kept: BUY ≥ +{num(v['buyAtLeast'])}, AVOID ≤ {num(v['avoidAtMost'])}.
2. Category weights: valuation 25, profitability 20, growth 15, cash flow 15, leverage 10, liquidity 5, price trend 5, news 5.
3. V2 absolute P/E kept at its low weight (0.5). No sector-specific thresholds in v1.
4. Peer P/E is skipped for sector-only peer sets (acceptable).
5. "Momentum" is shown everywhere as **Price trend (descriptive)** with the note "describes the past trend, not a forecast".
6. Wording kept: BUY / HOLD / AVOID / INSUFFICIENT DATA, subtitle "{cfg['subtitle']}", disclaimer always visible.
7. Confidence "High" requires confidence ≥ {num(v['confidenceLabels']['high'])} AND completeness ≥ {num(v['confidenceLabels']['highMinCompleteness'])}.

Thresholds remain editable in `backend/app/data/rules.config.json`.

## 9. Known limitations

- Statement data comes from Yahoo Finance only; some companies (especially Indian) have missing quarters or fields. Missing data lowers confidence, it is never filled in.
- Period EPS and EBITDA are sometimes derived or normalised (labelled in the evidence), and annual EPS is an approximation (period-end shares).
- Peer sets come from our constituent lists (Nifty 100, S&P 500); companies outside them get no peer comparison.
- No sector-specific thresholds in v1: banks, capital-light and capital-heavy businesses are judged with the same generic bands (banks only skip the rules that do not apply).
- Thresholds were chosen from general financial-analysis conventions, **not** back-tested. They are proposals for your review.
"""

if __name__ == "__main__":
    out = ROOT.parent / "Docs" / "SCORECARD_RULES.md"
    out.write_text(md, "utf-8", newline="\n")
    print("wrote", out, len(md), "chars")
