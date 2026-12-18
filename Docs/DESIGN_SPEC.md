# VERACITY — Design Spec (Google Finance-inspired terminal)

Differences from the original spec/design direction are marked **[Δ]**.

## 1. Principles
Data: Yahoo Finance is the only market/financial source (see ARCHITECTURE.md); every panel must show a Data-unavailable state for anything Yahoo does not provide (e.g. period EPS, ESG).
Clean, information-dense, calm. Google Finance's layout clarity + Bloomberg's data density. Layer 1 (terminal) looks like a market site; Layer 2 (research) is clearly labelled as an analyst workflow. Not a chatbot: AI is a button and a tab, never the home page. **[Δ]** Original direction called for a Bloomberg-terminal tab strip (Overview…Ask AI) as the primary layout and a "Research progress" as the main action; now the stock page follows Google Finance (quote header → chart → key stats → financials → about → news → similar) and the research workflow is an on-demand layer.

## 2. Home page layout
```
┌ Header: logo · global search (/) · theme toggle · [flags: sign-in hidden] ┐
├ Indices strip (horizontal scroll): S&P 500 · Nasdaq · Dow · Russell · Nifty 50 · Sensex · FTSE · Nikkei · … │
│   each card: name, value, ▲/▼ sign change, %, mini sparkline from real series (or none) │
├ Left (≈ 66%)                              │ Right (≈ 34%)                     │
│  Market summary chart (selected index,    │  Watchlist (localStorage)         │
│  1D/5D/1M/6M/YTD/1Y/5Y/Max)               │  "You may be interested in"       │
│  Tabs: Gainers · Losers · Most active     │   (recently viewed — real, local) │
│  table: symbol, name, price, Δ, %, volume │  Market status (open/closed,      │
│  Market news (source · time · link)       │   per region, with local times)   │
└ Footer disclaimer bar (always visible) ───────────────────────────────────┘
```
Region switch (US · India · Global) for indices/movers. If a movers source fails: "Data unavailable" panel with retry, never fallback lists.

## 3. Stock page layout
```
Header (as above)
Breadcrumb · Exchange · Currency
┌ Quote header ─────────────────────────────────────────────────────────────┐
│ Name  SYMBOL  · Exchange                [☆ watch] [Research this company]  │
│ 338.48 USD   ▼ −2.95 (−0.86%)  Today   [Live|Delayed|Closed] · updated 15:32:10 │
│ After hours: …(if provided)                                              │
├ Chart (range 1D 5D 1M 6M YTD 1Y 5Y Max · line/candle · volume bars)      │
├ Key stats grid: Prev close · Day range · 52-wk range · Market cap · Avg vol · P/E · Div yield · EPS · Beta │
├ Tabs below: Overview | Financials | News | Similar | (Research*) | (Report*) | (Ask AI*)  │
│   Financials: Income / Balance / Cash flow × Quarterly / Annual, multi-year table, tabular numerals │
│   About: description, CEO, employees, HQ, website, sector/industry       │
│   News: source · time · headline (link)                                  │
│   Similar companies: compact table (price, %, market cap, P/E)          │
└ Footer disclaimer bar ───────────────────────────────────────────────────┘
* Research tabs appear after "Research this company" is pressed (or a cached report exists).
```
Research mode: a right-side drawer/panel with the live step checklist, then a Recommendation tab: verdict badge, confidence + data completeness, "Why" rules each linked to evidence, grounded narrative, "Analysis unavailable — retry" state, Report download, Ask AI.

## 4. Tokens
Dark default (`data-theme="dark"`), light toggle, persisted in localStorage, respects `prefers-color-scheme` on first visit.

| Token | Dark | Light |
|---|---|---|
| `--bg` | #0e1013 | #ffffff |
| `--surface` | #16191e | #f6f7f9 |
| `--surface-2` | #1d2127 | #eceff3 |
| `--border` | #2a2f37 | #dadde3 |
| `--text` | #e8eaed | #1f2328 |
| `--text-muted` | #9aa0a6 | #5f6368 |
| `--accent` (single, amber) | #f2a93b | #b86e00 |
| `--gain` | #34c38f | #0b7a4b |
| `--loss` | #ff6b6b | #c5221f |
| `--neutral` | #9aa0a6 | #5f6368 |
| `--focus` | #8ab4f8 | #1a73e8 |

Gain/loss are used **only** for price change and P/L, always with ▲/▼ and +/− sign (colour-blind safe); never for decoration. Contrast target ≥ 4.5:1 for text, ≥ 3:1 for UI. Accent used for primary action ("Research this company"), active tab, focus accents.

**Type:** UI font Inter/system-ui; **numbers** `font-variant-numeric: tabular-nums` with `ui-monospace` stack for tables/quotes; right-aligned numeric columns.
Scale (px): 11 caption · 12 meta · 13 table · 14 body · 16 lead · 20 section title · 28 quote price · 36 hero price. Line-height 1.4 (1.2 for numbers).
**Spacing:** 4-px base (4/8/12/16/24/32). Radius 8 (panels), 6 (controls), 999 (chips). Borders 1 px `--border`; panel elevation by border, not shadows.
Motion: 150 ms ease; respect `prefers-reduced-motion`; price tick flash (≤ 400 ms) only on change.

## 5. Components
Header, GlobalSearch (cmd-style dropdown, equities/ETFs first, exchange + currency), ThemeToggle, IndexCard (+sparkline), MarketChart, MoversTable, NewsList, MarketStatus, Watchlist (localStorage), QuoteHeader, FreshnessBadge (Live/Delayed/Closed/Stale + time), PriceChart (ranges, line/candle, volume, crosshair tooltip), KeyStatsGrid, Metric (value or "Data unavailable", click → EvidenceDrawer), EvidenceDrawer, FinancialsTable (period toggle), AboutPanel, SimilarTable, NewsItem, ResearchButton, ResearchProgress (live step checklist), VerdictBadge, WhyList, NarrativePanel, ReportPanel (download .md/.html), AskAI (cited answers), DisclaimerBar, Skeleton, EmptyState, ErrorState (retry), ShortcutsDialog.

States: every data component has skeleton → data → empty → error(+retry) → stale. No spinner-only screens.

## 6. Keyboard shortcuts
`/` focus search · `Esc` close drawer/dialog · `g h` home · `1…7` chart ranges (1D,5D,1M,6M,YTD,1Y,5Y; `0` = Max) when chart focused/hovered **[Δ]** (replaces tab-number shortcuts) · `[` `]` previous/next tab · `r` start research (stock page) · `t` toggle theme · `w` add/remove from watchlist · `?` shortcuts dialog. Ignored while typing in inputs.

## 7. Accessibility & responsive
Landmarks and headings, visible focus ring, aria-labels for icon buttons and charts (data table alternative via "View as table"), sign + arrow beside colour, 360 px minimum width: sidebar collapses, tables scroll horizontally with sticky first column, chart height adapts. axe-core check in tests (dev dependency).

## 8. Differences from the original spec — summary
1. Terminal-first (Google Finance structure) instead of research-first Bloomberg tabs; research is an on-demand layer. **[Δ]**
2. Single dark/light token set replaces the current split light landing / dark company page. **[Δ]**
3. Recommendation verdict label "AVOID" (not "SELL") and "INSUFFICIENT DATA" state. **[Δ]**
4. Local watchlist is browser-only (no sync), consistent with "no watchlist synchronisation" exclusion. **[Δ clarification]**
5. ESG tab only if a real source exists; otherwise hidden. **[Δ]**
6. Chart-range keyboard shortcuts instead of tab-number keys. **[Δ]**

## 9. As built in M3 (differences from the spec above)
- Dark is the default and the saved choice is restored before first paint; the OS `prefers-color-scheme` is **not** consulted (owner asked for dark default).
- Home has no separate "region" switch for indices: US, India and global indices are all in one strip; the **movers** table has the US/India switch.
- India movers are ranked from Nifty 50 + Next 50 config lists (disclosed on screen); "Most active" for India = traded value.
- ESG tab removed everywhere (0/10 coverage at Yahoo). "Research this company" is a disabled button labelled "Coming soon".
- Candle mode and a "View as table" toggle were added to the chart; crosshair = vertical line + OHLCV tooltip.
- `Metric` click opens a small source popover (source, as-of, formula); the full evidence drawer is M5.
- Financial statements show `ƒ` (derived), `n` (normalized) and `r` (reported) markers, and a banner when statement currency differs from the share-price currency (INFY.NS: USD vs INR).
