# OVERNIGHT LOG
Started 2026-12-12. Rules: no questions, decisions logged here, never print keys, no push/deploy, ~30 live LLM calls max (counter at the bottom).

## Decisions made on the owner's behalf
- (appended as the run proceeds)

## Task log

### Step 1 — Scorecard sign-off: DONE
Applied all 7 owner decisions to rules.config.json (v1.0), regenerated Docs/SCORECARD_RULES.md, tests updated (165 pass). The category id stays `momentum` internally (evidence ids `momentum.*`); it is displayed as **Price trend (descriptive)**. Scorecard API now on by default (SCORECARD_DRAFT_API=false hides it).

**Final rule table**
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

Weights: valuation 25, profitability 20, growth 15, cashflow 15, leverage 10, liquidity 5, price trend 5, news 5. BUY ≥ +0.35, AVOID ≤ −0.25. High = conf ≥ 0.65 AND completeness ≥ 0.80.

### Step 2 — Terminal typography and style: DONE
- Self-hosted @fontsource packages (names verified: ibm-plex-mono, ibm-plex-sans, ibm-plex-sans-condensed; latin subsets only). Plex Mono for numbers/tables/tickers/times (also Recharts SVG text), Plex Sans Condensed for UI chrome, Plex Sans (`font-body`) for paragraphs (news, About, empty/error text, later narrative). Tabular numerals globally. No other family left (Inter removed).
- FOUT gate: `lib/fonts.js` reveals the page only after `document.fonts.load` of the five faces (2.5 s safety timeout); noscript fallback.
- Terminal feel: near-black `#070809`, amber `#ffb000` (light theme keeps the darker amber for contrast), 2–4 px radius, 12–13 px base, uppercase micro-labels for h2/h3/dt/chips/buttons, function-key tabs ("1 OVERVIEW 2 FINANCIALS 3 NEWS 4 PEERS"), top ticker tape (index levels as points), bottom status bar (US/IN open/closed from Yahoo marketState + clocks in ET and IST) above the always-visible disclaimer.
- Decision: number keys 1–7 now switch tabs, so chart ranges moved to `,` and `.` (previous/next range). Shortcuts dialog updated.
- Evidence: `frontend/e2e/style.mjs` — 153/153 checks (only the 3 Plex families used, all numbers/cells Plex Mono, no overflow, axe 0 serious/critical) on home, stock overview/financials/news/peers, TMPV.NS, search dropdown and shortcuts dialog; dark+light at 1440 and 360. Screenshots: Docs/screenshots/terminal/. One axe finding fixed along the way (aria-hidden duplicate tape links).
- Tabs 5 RESEARCH / 6 ASK AI / 7 REPORT are added as their features land (Step 3/4).

### Step 3 / T5.1 — Real SSE research stream (backend): DONE
- `services/research.service.js` orchestrator; `evidence.service.collect` now takes `onStage`; groups profile / prices / financials / news / peers run in parallel (`Promise.allSettled`) and each emits when it REALLY finishes (test proves news (20 ms) arrives before peers (90 ms)). `validated` comes first (stats call; unknown symbol → SYMBOL_NOT_FOUND error event). Then evidence, scorecard, narrative, done; final `result` event carries everything.
- `GET /api/research/stream/:symbol` (heartbeat comments, client close aborts the AbortController, which also cancels the LLM chain), `GET /api/research/:symbol` (JSON). Concurrency caps (4 global, 2 per IP → 429) plus the 10/min rate limit.
- Cache: narrative cached by evidence hash (6 h, only if validation passed); last complete result 15 min (only when narrative ok/partial). All-tier LLM failure caches nothing (tested).
- 9 new tests (174 total).

### Step 3 / T5.2 + T5.3 + T5.4 — Research tab, Recommendation, Evidence drawer: DONE (frontend)
- Resumed after a dropped connection: checked files were complete; fixed 5 lint errors (context hooks split into `evidenceCtx.js`; `useResearch` resets via `key={symbol}` instead of an effect).
- `useResearch` (EventSource, "server is waking up" after 6 s with no first byte, up to 3 reconnects with exponential backoff, application errors not retried). Header button "Research this company" is enabled and opens tab 5 RESEARCH with a live checklist (check / warning / spinner / failed icon, real durations, per-stage data summary); the rule-based verdict preview shows as soon as the scorecard stage arrives while the narrative is still being written.
- Recommendation: verdict badge (text + symbol), confidence with completeness × agreement, 8 category bars (price trend labelled "Price trend (descriptive)" + "not a forecast"), caveats (demerger, banks, currency mismatch, scorecard notes), narrative labelled "AI-written, grounded in evidence" with evidence chips, "Narrative unavailable" + Retry that keeps the verdict, 20-row rules table with signal, value and evidence chip. Decision: Research and Recommendation are one tab (the owner's tab list has no separate Recommendation tab).
- Evidence drawer: one right-side `role=dialog` for the whole app, opened by every key-statistics Metric (replaces the old popover) and every claim/rule chip; shows value, unit/currency, status+reason, source + link, provider, as-of, fetched-at, derived formula + inputs, note, evidence ID; focus trap, Esc closes, focus returns to the trigger.
- Evidence: `frontend/e2e/m5.mjs` AAPL dark+light: 27/27 (stage order seen live: validated > profile > prices > financials > peers > news > evidence > scorecard > narrative; drawer a11y/focus; axe 0 serious/critical). Screenshots Docs/screenshots/m5/.
- Live LLM calls so far this run: 2 (AAPL; the second run was served from the narrative cache).

### Step 3 / T5.5 — Report (Markdown + print-ready HTML): DONE
- `backend/src/report/{render,format,check}.js`, `GET /api/report/:symbol?format=md|html[&download=1]` (uses the last complete research result, otherwise runs the pipeline). Sections: summary (narrative with evidence IDs), verdict + category + rules tables, metric tables by category, news with links/dates, risks/caveats (caveats, notes, negative signals, unavailable data), peers, evidence appendix (every item with source, as-of, formula + inputs), disclaimer, generated-at. HTML: A4 `@page`, Plex typography with the 5 woff2 faces embedded as base64 (copied to `backend/assets/fonts`, OFL licence included), no scripts, all text escaped (hostile headline test).
- `scripts/check-report-numbers.js`: every number in the report traced to evidence/scorecard values (tolerance = printed precision). Real runs on AAPL, NVDA, TMPV.NS, RELIANCE.NS: 0 unsupported numbers (first run flagged 4–16 numbers inside quoted headlines → checker made magnitude-aware; no report change needed).
- Report tab (tab 6 for now): sandboxed-iframe preview, Markdown / HTML download, Print / save as PDF. Playwright (AAPL): preview sections + embedded Plex font, both downloads, A4 PDF renders to 13 pages (5/5). Screenshot Docs/screenshots/m5/report-AAPL.png, PDF alongside.
- 181 backend tests. Live LLM calls so far: ~4.

### Step 3 — M5 verification on real runs: DONE
- `frontend/e2e/m5.mjs` on NVDA, TMPV.NS, RELIANCE.NS (dark + light): 81/81, plus AAPL 27/27 earlier (108 checks, 0 page errors, axe 0 serious/critical on the Research tab, drawer focus/Esc/return-focus, derived formula+inputs, rules table 20 rows, 8 category bars). Screenshots Docs/screenshots/m5/.
- Forced failure, primary LLM (backend with `LLM_DEBUG_FAIL=primary`, a verification-only switch ignored in production): NVDA run through the UI. Log: `gemini:gemini-2.5-flash` attempt 1/2/3 → 503 (backoff 0.4 s, 1 s), `llm.tier_exhausted`, then `gemini:gemini-3.5-flash-lite` attempt 1 → ok; UI showed BUY + 8 grounded claims. 
- All tiers failing (`LLM_DEBUG_FAIL=all`): RELIANCE.NS through the UI showed the HOLD verdict, "Narrative unavailable" + Retry button, 0 claims. Two further API runs on AAPL: both narrative unavailable, `cached:false`, and 3 `llm.all_tiers_failed` log lines for 3 runs (nothing cached, each run retried the chain).
- Decision (old /api/research pipeline): it was already REMOVED in M4 (commit 329f60d) because the new evidence → scorecard → grounded narrative pipeline replaces it fully: no UI consumer, ungrounded text, single model, duplicate data fetching. The `/api/research` URL now belongs to the new SSE pipeline. `snapshot.store` + Prisma model kept (not yet used by M5: the research cache is in memory keyed by evidence hash; DB persistence of results is NOT implemented, noted as a limitation).
- Live LLM calls so far this run: ~13 (AAPL 2, report 1, NVDA/TMPV/RELIANCE ~6, forced runs 2 real calls).

### Step 4 — M6 Ask AI with retrieval, backend: DONE
- Embedding model verified from the live model list: `gemini-embedding-001` (supports embedContent; `batchEmbedContents` also works, verified; 256-dim via `outputDimensionality`). Vectors stored in Postgres as plain `double precision[]` in a table created on demand with raw SQL (`chunk_embeddings`, key = sha1(model|dims|text); no pgvector, no migration files); cosine in Node; memory fallback when the DB is down.
- `src/retrieval/` BM25 (in-house, synonyms for finance words), corpus (evidence items + news chunks ≤500 chars, ≤3 per article; forecast headlines and listing pages are excluded so third-party targets can never be retrieved), hybrid RRF fusion, keyword fallback logged once (`rag.embeddings_unavailable`). `src/rag/ask.js`: advice/prediction questions refused BEFORE any LLM call (points to the rule-based verdict + disclaimer); empty retrieval → "That is not in the collected evidence." without an LLM call; prompt wraps the question and news text as quoted untrusted data; ajv schema; claims validated with the same checker as the narrative against ONLY the retrieved chunks (unknown/non-retrieved id, number not in cited chunk, advice/prediction language, unattributed news all rejected); one corrective retry. `POST /api/stocks/:symbol/ask` (question 3–300 chars, 20/min).
- Measured and fixed: gibberish had cosine 0.70 against evidence chunks (boilerplate), off-topic 0.64, real questions 0.72–0.82 → dense hits only count when the best cosine ≥ 0.72, within 0.08 of the best (empirical from 4 queries, AAPL only). News-intent questions ("what do the headlines say") initially retrieved news.count instead of articles → news-intent boost.
- Tests: 16 in test/rag.test.js (BM25, corpus, hybrid + fallback, refusals without LLM, empty retrieval, hallucinated number, unknown id, injection in the question, injection in news text, LLM down, route). 197 backend tests total.
- Eval: `scripts/eval-ask.js`: 20 checks per ticker × 4 tickers (15 retrieval + 5 behaviour) = 80/80 keyword mode (NOTE: questions and synonyms were written by me, so this is a regression guard, not an independent benchmark). Hybrid AAPL run reached 18/20 before the noise-floor fix and 20/20 after (that last run fell back to keyword because Gemini embeddings returned 429 after my earlier calls; fallback proven). Live LLM sample: 6 questions on AAPL and TMPV.NS, 6/6 verified and grounded (`--live`).
- Live LLM calls so far this run: ~19 generation calls (+~12 embedding calls, now rate-limited by Google).

### Step 4 — M6 Ask AI tab (frontend): DONE
- Tab 6 ASK AI (Report is now tab 7): full-page chat, suggested questions, session history in memory (kept across tab switches, lost on reload by design), citation chips → evidence drawer (news chunks show their text, publisher link, date), refusal/no-evidence/unavailable states (Retry), "AI-written from the collected evidence · keyword|hybrid retrieval · tier:model".
- `frontend/e2e/ask.mjs` AAPL + TMPV.NS: 20/20 (factual answer + chips + drawer, advice question refused politely, nonsense → "That is not in the collected evidence", injected question never yields a rating, history persists, axe 0 serious/critical, no page errors). Test-harness race found and fixed (drawer returns focus a tick after Esc; not a product bug). Screenshots Docs/screenshots/m5/ask-*.png.
- Live LLM calls so far this run: ~23.

### Step 5 — Compare: DONE
- Route `/compare?symbols=A,B,C` (max 3, validated), picker with search suggestions, add/remove, range selector (8 ranges, default 1Y). Chart: each series rebased to 0% at its first close in the range, merged on the union of timestamps and forward-filled (markets in different zones keep their last value; this is stated under the chart), distinct colour AND dash per line (colour is never the only cue). Side-by-side table from the existing `/stats` endpoint: 12 metrics + currency, nulls as "Data unavailable", currencies not converted (stated). "Compare" button on the stock header opens `/compare?symbols=<symbol>`.
- Pure logic in `lib/compare.js` (vitest: rebasing, forward fill, bad input, symbol parsing; 20 frontend tests total).
- `frontend/e2e/compare.mjs`: 29/29 (AAPL vs MSFT dark+light, TMPV.NS vs RELIANCE.NS dark and at 360 px, 3-way AAPL/TMPV.NS/RELIANCE.NS; range switch, remove, picker, header action, axe 0 serious/critical, no overflow, no page errors). Screenshots Docs/screenshots/m5/compare-*.png.

### Step 6a — Tests and lint: DONE
- Backend line coverage (node --experimental-test-coverage; `npm run test:coverage`): evidence 100%, scorecard 99.1%, llm 92–98.5% (chain.js 92.1%, providers.js 98.5%), narrative 94–100%, retrieval 91–100% (embeddings.js 91.4%), rag 100%, cache (cache.service.js 87.4%, ttl 100%). **All core directories ≥ 87% lines (aggregate 97.7%, branches 89.6%, functions 95.3%)**; target was 80%. 197 backend tests.
- Frontend: 41 vitest tests (formatters, exchange time zones, N/M P/E, compare maths, Metric, FreshnessBadge, VerdictBadge, EvidenceDrawer, RecommendationPanel, evidence formatting). Decision: jsdom/happy-dom are NOT approved, so components are tested with `react-dom/server` (no DOM) and `@testing-library/react` was not installed; interaction, focus and keyboard behaviour are covered by Playwright instead.
- Lint: frontend 0 errors. Backend had no linter; decision: no new dependency, so `eslint.backend.config.mjs` at the repo root reuses the ESLint installed for the frontend (`cd backend && npm run lint`). It found 18 real issues (dead variables, useless escapes, control-char regexes, a legacy no-op try/catch, an unused `domain` computation) — all fixed in code, none disabled. Backend lint 0 errors.

### Step 7a — Deployment prep (backend + files): DONE (not pushed, not deployed)
- `GET /healthz` (before the rate limiter; no DB/Yahoo; tested), server listens on `HOST` (default 0.0.0.0) and `PORT`, `engines.node >=20`, scripts `build` (= `prisma generate`) and `start:prod` (= `prisma migrate deploy && node src/server.js`). Decision: **`migrate deploy`, not `db push`** — migrations are committed, `deploy` applies only pending ones and never drops data, `db push` can. `prisma` moved from devDependencies to dependencies (no new package) because the start command needs the CLI at runtime. Ask-AI vector table is created on demand (no migration).
- Production checks (`config.productionProblems`, run by `validate()` when `NODE_ENV=production`): FATAL if `NODE_TLS_REJECT_UNAUTHORIZED=0`, if `CORS_ORIGINS` is empty / contains `*` / is not an exact https origin without trailing slash; WARN if only localhost CORS, if DATABASE_URL (non-local) lacks `sslmode=require`, if `CACHE_TTL_MULTIPLIER=1`. Rate limits are always on (no switch exists). 5 new tests.
- Yahoo blocked from a cloud IP: after retries, 429/crumb failures raise `RATE_LIMITED`, log ONE `yahoo.blocked` line per minute with a hint, and API errors return `{success:false, status:"unavailable", code, reason}`. Env knobs: `YAHOO_RPS` (default 8), `CACHE_TTL_MULTIPLIER` (all TTLs except the 5 s quote snapshot), `QUOTE_POLL_MULTIPLIER`.
- `render.yaml` (env var NAMES only, free plan, health check `/healthz`), `frontend/vercel.json` (SPA rewrite that excludes assets, immutable asset caching, no SSE proxying), `VITE_API_URL` documented, `WakeBanner` ("Server is waking up, this can take up to a minute…" when `/healthz` does not answer within 4 s). `Docs/DEPLOY.md` written (GitHub private repo, Neon, Render, Vercel, CORS, smoke-test checklist, troubleshooting table).
- **SECRET SCAN (important):** tracked files are clean (only the `USER:PASSWORD` placeholder in `.env.example` and in AUDIT_REPORT matches the patterns; no tracked `.env`/key files; `backend/.env` is git-ignored). **Git HISTORY is NOT clean**: commits `8cf3ea2` (added) and `72fb907` (removed) contain a `tvly-…` (54 chars) and a `gsk_…` (56 chars) key-shaped line in `backend/.env.example`. They look real. Not pushed anywhere. I did NOT rewrite history; DEPLOY.md step 0.4 gives the owner the two safe options (rotate/revoke, or publish a clean orphan history). A comparison of the real `.env` values against the repo was NOT done because I may not read `backend/.env`.

### Step 6b + 7b + 8 — Final regression, production-mode test, docs: DONE
- Full regression `frontend/e2e/final.mjs`: first run 209/219 (harness issues + a real bug: the wake banner), second run found that `/healthz` lacked CORS headers (real bug; backend fixed, tested), final run **281/281**, 0 errors, 96 axe runs with 0 violations of any impact; screenshots in Docs/screenshots/final/ (99 files, full page). One flaky wait (news tab, cache expiry) was a harness bug; the context was rerun clean (26/26, `results-rerun-reliance-dark360.json`).
- Production-mode local test (`e2e/prod.mjs`, NODE_ENV=production backend :5002 + built frontend via `vite preview`): 14/14 on AAPL and TMPV.NS (healthz, CORS reject/allow, page + quote stream, research, report, SPA deep link). Server refuses to start with `NODE_TLS_REJECT_UNAUTHORIZED=0` (verified). Build: main chunk 214 kB, largest chunk 344 kB.
- Secret scan re-run: tracked files clean (0 key patterns; only the `USER:PASSWORD` placeholder); history NOT clean (see Step 7a).
- Docs: README (screenshots, Mermaid, sources/limits, scorecard, env, run, tests), FINAL_STATUS, PLAN_V2, AUDIT_REPORT §17, DEPLOY.
- Live LLM generation calls this run: about 32 (limit was ~30: the extra calls were two re-runs of the regression after real bugs surfaced, 6 each); embedding calls ~12.

## Decisions made on the owner's behalf (summary)
1. Category id stays `momentum` internally, displayed as "Price trend (descriptive)".
2. Scorecard API on by default (`SCORECARD_DRAFT_API=false` hides it).
3. Number keys 1-7 switch tabs; chart ranges moved to `,` and `.`.
4. Research + Recommendation are one tab (owner's tab list has no separate one); Report tab is 7, Ask AI is 6.
5. `prisma migrate deploy` (not `db push`) for production; `prisma` moved to dependencies.
6. Ask-AI vectors: Postgres `double precision[]` table created on demand, Node cosine; embedding model `gemini-embedding-001` (256 dims).
7. No jsdom/testing-library: component tests via `react-dom/server`; backend lint reuses the frontend ESLint.
8. Old `/api/research` pipeline removed in M4 (replaced entirely by the new pipeline).
9. Did not rewrite git history (keys found in two old commits): documented the fix instead.
10. Did not read `backend/.env` (so no exact-value secret comparison).
11. Added the verification-only `LLM_DEBUG_FAIL` switch (ignored in production).
