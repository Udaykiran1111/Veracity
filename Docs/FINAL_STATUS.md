# VERACITY: final status (2026-12-12, end of the overnight run)

Honest summary. "Verified" means I ran it and saw it work; "unverified" means it could not be tested here.

## Current status (after the cut-over to Python)

**Python (FastAPI) is the only backend** (`backend/`); it replaced an earlier Node backend.

- **Verified on the final tree:** backend pytest 249 passed (coverage 89 %; evidence/narrative/scorecard/retrieval/rag/report/llm 92-99 %), `ruff` clean; frontend vitest 44 passed, ESLint 0 errors; contract suite 118/118 against the running server; full browser regression `frontend/e2e/final.mjs` 281/281, 0 page/console errors, 96 axe runs with no serious/critical violations; forced LLM failure through the UI (primary down -> fallback tier answers; all down -> verdict + "Narrative unavailable" + retry, nothing cached).
- **Known limitations:** Yahoo is an unofficial source (may delay, rate-limit or block a cloud IP; Google News RSS and Yahoo search also answer 429 after heavy testing, which the backend reports as a failed source); deployment (Render/Vercel/Neon) is prepared but untested on real hosts; no load test; scorecard thresholds are generic and not back-tested; no authentication (anyone with the URL spends your LLM quota); the Ask AI hybrid retrieval with a real Postgres table is only tested with a fake pool; `yfinance` is pinned (1.8.0) because its session layer can change between versions; the repository history contains two key-shaped strings (see `Docs/DEPLOY.md` section 0); developed and tested on Windows 11 + Python 3.13 + Edge only.
- **Differences from the Node original** (all in `Docs/history/PY_PORT_LOG.md`): no empty padding columns in statement tables; reported zeros are shown as 0; cosmetic wording in rejected-claim reasons.
- **Commands**
  ```bash
  # backend (port 5000)
  cd backend && python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt
  cd backend && PORT=5000 .venv/Scripts/python -m uvicorn app.main:app --port 5000
  # frontend (port 5173)
  cd frontend && npm ci && npm run dev
  # tests
  cd backend && .venv/Scripts/python -m pytest -q --cov=app && .venv/Scripts/python -m ruff check .
  cd frontend && npm test && npm run lint
  cd contract && BASE_URL=http://localhost:5000 ../backend/.venv/Scripts/python -m pytest . -q
  cd frontend && node e2e/final.mjs                                   # both servers running
  cd backend && LLM_DEBUG_FAIL=primary|all  (backend env, then)  cd frontend && BASE=http://localhost:5173 node e2e/forced.mjs AAPL narrative|unavailable
  ```
- **Node rollback:** described in `history/CUTOVER.md`; it needs the private development history.

*The sections below are the history of earlier stages; where they mention Node commands they describe the original backend.*

## Update (Python backend port, branch `python-backend`)

- **`backend-py/` (FastAPI) is a drop-in replacement for `backend/`** (same endpoints, JSON shapes, SSE events); `backend/` and the React app are unchanged (the Node tree was left unchanged). Nothing was cut over, pushed or deployed; the steps are in `Docs/history/CUTOVER.md`.
- **Verified:** contract suite 118/118 on Python (Node 118/118, one later run 117/118 because Yahoo search rate-limited the Node process); same-input conformance Node vs Python for evidence, scorecard, AI prompt, validator and report (exact equality, 9 input variants); live comparison of 7 symbols (2,304 fields identical, 28 differences, all explained); full browser regression against the Python API 281/281 with 96 axe runs and 0 serious/critical; forced LLM failure through the UI (primary down -> fallback tier answers; all down -> verdict + "Narrative unavailable"); 267 pytest tests (coverage 89 %, pure-logic packages 92-99 %), ruff clean. Node 203/203, frontend 44/44, lints 0 errors still pass.
- **Differences (reasons in `Docs/history/PY_PORT_LOG.md`):** no empty padding columns in statement tables; reported zeros kept as 0; cosmetic JSON-schema wording; a malformed RSS feed yields no items.
- **Unverified:** real Render/Neon deployment of the Python service, Yahoo from a cloud IP, load, a major yfinance upgrade, Postgres embeddings with a real database.
- Docs: `history/PY_PORT_LOG.md`, `history/PY_DATA_COVERAGE.md`, `history/PY_DIFF_REPORT.md`, `history/CUTOVER.md`, `history/PYTHON_PORT_PLAN.md` (the plan this followed), `EXPLAIN.md` (updated), `DEPLOY.md` (Python appendix), `render-py.yaml`.

## Update 2026-12-12 (UI refresh and docs)

- **UI:** "Terminal" tag removed (wordmark only). Borderless, floating layout across all pages and both themes: no outlined panels, cards, tiles, inputs, chips, buttons, drawers or dialogs. Kept: keyboard focus rings, faint row dividers in dense tables, amber selected states (underline or inset bar). Verdict badge uses a plain surface with an inset underline because tinted backgrounds failed light-theme contrast (4.4:1).
- **Home layout:** news capped at 6 with "Show 6 more"; columns end within 100 px of each other at 1920x1080 and 1440x900, and the page stacks cleanly at 360 px.
- **Numbers:** Compare and every `formatMetric` caller now use compact money ($4.92T, Cr / L Cr for INR); chart range label is "MAX" everywhere. A scan for raw numbers (8+ digit runs, 4+ decimals, NaN, undefined) on home, AAPL tabs and Compare found none.
- **Verification:** `e2e/borderless.mjs` 130/130 (0 serious/critical axe in both themes incl. colour contrast, no outlined boxes, no raw numbers). (Verification screenshots are not kept in the repository.) Backend tests 203/203, frontend 44/44, both linters 0 errors. Full regression `e2e/final.mjs`: 280/281, 0 page errors, 96 axe runs with no serious or critical violations. The one miss ("US/India switch drives movers AND news", dark 1440) was a fixed 3.5 s wait that raced the India movers fetch; it passed in the other two contexts. I changed the check to wait for the content and re-tested that step three times (it passed 3/3), but I did **not** re-run the whole regression after that change.
- **Docs added:** `Docs/EXPLAIN.md` (pitches, diagrams, code map, 36 viva questions, demo script), `Docs/history/PYTHON_PORT_PLAN.md` (analysis only; recommends porting, if at all, after the first deployment).

## Completion by area (my estimates, not measurements)

| Area | % | Basis |
|---|---|---|
| Market terminal (Layer 1) | **88** | live quotes/SSE, charts, statistics, statements, news, peers, movers, watchlist, Compare, exchange-time and INR/USD formatting, all browser-verified. Gaps: Yahoo-only data (delays, no ESG, missing Indian quarterly cash flow), official constituent CSVs not supplied, no portfolio/auth (excluded by design) |
| Research agent | **85** | real SSE stages, evidence (83 items), scorecard v1.0, 3-tier LLM chain with fallback proven, validator-checked narrative, drawer, report. Gaps: results not persisted in Postgres; thresholds generic and not back-tested; validator checks numbers/wording, not meaning |
| RAG / Ask AI | **75** | BM25 + optional embeddings, grounded answers, refusals, injection tests, eval. Gaps: hybrid mode verified only on AAPL and then rate-limited by Google; eval questions authored by me; embedding threshold empirical; no multi-turn memory on the server |
| UI polish (terminal style) | **85** | Plex typography self-hosted, tape, status bar, function-key tabs, light theme, 360 px. axe: 0 violations of any impact in 96 runs. Gaps: no screen-reader or real-device test; Edge only |
| Deployment readiness | **70** | healthz, prod checks, knobs, render.yaml, vercel.json, DEPLOY.md, production-mode local run. Nothing was deployed: Render/Neon/Vercel behaviour and Yahoo-from-cloud-IP are unverified |
| **Overall** | **82 / 100** | |

## Done and verified

- **Tests:** backend 203 `node:test` tests (mocks only); line coverage evidence 100%, scorecard 99%, llm 92-98%, narrative 94-100%, retrieval 91-100%, rag 100%, cache 87% (aggregate 97.7%). Frontend 41 vitest tests. Lint: frontend 0 errors, backend 0 errors (backend lint reuses the frontend's ESLint, no new dependency).
- **Browser regression** (`frontend/e2e/final.mjs`): 281/281 checks, AAPL, NVDA, TMPV.NS, RELIANCE.NS; dark and light at 1440 px and dark at 360 px; home, search, every one of the 7 tabs, live research checklist, Recommendation, evidence drawer, report downloads, Ask AI (live and refusal), Compare. Full-page screenshots in `Docs/screenshots/final/` (99 files). Focused suites: style 153/153, research 108/108, ask 20/20, compare 29/29, report 5/5, Step 0 67/67, production mode 14/14.
- **LLM chain:** forced primary failure -> fallback tier answered (log shown); all tiers failing -> verdict shown, "Narrative unavailable", nothing cached (tested through the real UI).
- **Report numbers:** every number in the Markdown/HTML report traced to evidence (0 unsupported on 4 real runs).
- **Production mode:** `NODE_ENV=production` backend + built frontend (`vite preview`): AAPL and TMPV.NS render, quote stream connects, research and report work, CORS rejects unknown origins, the server refuses to start with TLS verification disabled.

## Not done / skipped

- Nothing pushed or deployed (as instructed). `Docs/DEPLOY.md` is untested against real Render/Neon/Vercel.
- Official Nifty/S&P CSVs: loader built, files not provided (bundled best-effort lists in use, warning logged at startup).
- Research results are cached in memory only (6 h narrative / 15 min result); the Postgres snapshot store is not used by the new pipeline.
- Server-side chat history, PDF export (browser "Save as PDF" from the print-ready HTML works), sector-specific scorecard thresholds, authentication, server watchlist (excluded in v1).
- `@testing-library/react` and jsdom were not installed (not approved): component tests use `react-dom/server`; interactive behaviour is covered by Playwright.

## Known issues and risks

1. **Keys:** keep them only in `backend/.env` (git-ignored); revoke any key that was ever committed or shared.
2. **Scorecard is generic.** Example outputs of the draft run: AAPL BUY (P/E 37.8 scored -1 but margins, cash flow and trend scored high), NVDA BUY, TMPV.NS AVOID (loss-making TTM, demerger caveat), RELIANCE.NS HOLD. Thresholds are conventions, not back-tested; there are no sector-specific rules.
3. **Validator limits:** it rejects invented numbers, unknown IDs, advice and forecast language, but cannot judge whether a correct number is a good summary. Real model output was rejected several times during testing (an invented "70%", a derived percentage), which shows it works, but also that models do try.
4. **Yahoo:** unofficial; US stocks are flagged "Delayed (15 min)" even when seconds old; may rate-limit cloud IPs (handled with a single log line and an "unavailable" response, not tested from a real cloud IP).
5. **Embeddings:** Google returned 429 after my test calls; the app fell back to keyword retrieval (by design). Hybrid threshold (cosine >= 0.72) is based on measurements of four queries on AAPL.
6. **News:** Google News RSS is a terms-of-use grey area (switchable); Yahoo ticker news is loosely related for some tickers; news tone is a keyword count (5% weight).
7. **No authentication:** anyone with the URL can spend your LLM quota; only per-IP rate limits protect it.
8. Test harness quirks found and fixed (not product bugs): focus-return race after Esc, hidden-but-attached checklist, CSS-uppercased text matching, a status-bar `role=status` matching a wait selector.
9. Bugs found by the run and fixed: M&M.NS rejected by symbol validation; stuck "server is waking up" banner (cross-origin `/healthz` had no CORS headers); the report-number checker missed magnitude words in quoted headlines; the narrative validator allowed date digits to excuse a made-up number.
10. LLM budget: ~32 generation calls this overnight run (target ~30) plus ~12 embedding calls.

## How to start and test

```
cd backend  && npm ci && npm start            # :5000
cd frontend && npm ci && npm run dev          # :5173
cd backend  && npm test && npm run lint && npm run test:coverage
cd frontend && npm test && npm run lint && node e2e/final.mjs
```
