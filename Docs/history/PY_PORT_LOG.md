# Python port log (branch `python-backend`, baseline tag `node-baseline`)

Decisions and results, newest at the bottom. Node backend in `backend/` is untouched.

## Setup
- Python 3.13.11, venv in `backend-py/.venv` (git-ignored). Versions pinned in `requirements*.txt` (all pre-approved packages; `groq` SDK not used: plain httpx for Groq; `asyncpg` listed but DB use is optional with memory fallback).

## Phase 0: contract capture (done)
- `contract/capture.py` stores 165 golden responses from Node (:5000) in `contract/golden/` (8 symbols incl. one invalid; stats, about, news, peers, evidence, 6 statements, 8 chart ranges each; market, search, quotes). Volatile fields are kept in the files; tests never compare them.
- `contract/test_contract.py` (118 tests, `BASE_URL=... pytest contract`): envelope/error shapes, CORS and healthz headers, units, null-never-0, derived items carry formula+inputs, chart/statement shapes, golden equality for closed fiscal years and historical bars (tolerance), SSE event order (research: validated ... done), quotes stream, report, ask refusal.
- Result against Node: **118/118**. Findings that shaped the tests (real Node behaviour, now part of the contract): `hello` may arrive after the first cached `quote` on /api/quotes/stream; no `narrative` stage when `narrative=0`; Indian quarterly cash flow is `status:"unavailable"` + `reason`, `data:null`; `/api/market/indices` has only 4 US indices by default; `metrics.beta.unit == "number"`.
- Not captured (LLM cost): analysis?narrative=1, live Ask AI answers.
- Legacy endpoints with no frontend caller (`/api/market/overview|movers|news|snapshot|trending|earnings`, `/api/news/:company`, `/api/company/chart/:symbol`, `/api/watchlist`) will be ported last / as thin shims; decision logged then.

## Phase 1: skeleton (done)
- `backend-py/app/`: `config.py` (same env names; production checks incl. TLS override and CORS; `ENV_FILE`/`backend-py/.env` loaded in-process by the app only, never read by me), `ttl.py` (same TTL table + multiplier rule), `logger.py` (JSON lines, secret-named fields redacted), `errors.py` (same classification regexes, HTTP map, public codes, rate-limit/circuit => `status:"unavailable"`), `limiter.py` (token bucket + concurrency cap), `cache.py` (LRU + TTL + single-flight, failures/unavailable never cached), `security.py` (pure-ASGI Guard: security headers, CORS allow-list, preflight, 20 KB body cap, `/healthz` bypasses the rate limiter but still gets CORS headers, global + per-prefix fixed-window limits with Node's defaults 600/300/240/10/10/240), `main.py` (app factory, JSON error envelopes).
- Decisions: `DATABASE_URL` is optional (Node required it); NODE_ENV also accepted as APP_ENV; Starlette's own 500 handler sits outside the Guard, so a rare unhandled 500 lacks CORS headers (Node's did not have this edge); `req.ip` = socket peer as in Node (no proxy trust, same as Node).
- Tests: 16 pytest (infra); ruff clean.

## Phase 2: pure-logic modules (done)
Ported 1:1 (module names mirror Node): `evidence/{model,build,tone}`, `scorecard/scorecard` (+ `app/data/rules.config.json`, byte-identical to Node's, asserted by a test), `narrative/{numbers,untrusted,schema,validate,prompt,generate}`, `llm/{providers,chain}`, `report/{format,render,check}`, `retrieval/{bm25,corpus,embeddings,hybrid}`, `rag/ask`. Fonts copied to `backend-py/assets/fonts`.
- **Verification beyond ported unit tests:** `contract/gen_logic_golden.js` makes Node compute evidence, scorecard, prompt, narrative validation, Markdown and A4 HTML from 9 identical input variants (healthy, all missing, bank, demerger, negative EPS, cross-currency, short chart, sector peers, structural break); `tests/test_logic_vs_node.py` requires Python to match (deep-equal with 1e-9 float tolerance; prompt, Markdown and the whole HTML body exactly equal).
- **JavaScript semantics reproduced on purpose** (each found by that conformance test): `toFixed` rounds the exact binary value half-up whereas `toLocaleString` rounds the shortest decimal representation half-away; JS prints `-0` and Python `sum()` (3.12+) uses compensated summation, so sequential `seq_sum` is used wherever Node used `reduce`; JSON numbers printed as JS does (`40000000000`, not `4e10`/`40000000000.0`).
- Decisions: LLM providers use plain `httpx` REST with the same URLs/bodies as Node (no `google-genai`/`groq` SDK: identical behaviour, fewer moving parts; `google-genai` stays in requirements.txt unused, to be removed or used later); per-call timeout enforced both by httpx and `asyncio.wait_for`; abort = `Signal.aborted` checked between attempts plus asyncio task cancellation. JSON-schema error *text* differs from ajv (`jsonschema` messages) in "format:" reasons, nothing else.
- Tests so far: 117 pytest (infra 16, evidence+scorecard 32, narrative 37, llm 13, rag 20, conformance 18 -> see `pytest -q`).

## Phase 3: Yahoo provider (done)
- **Transport decision:** yfinance's high-level API (`Ticker.info`, DataFrames) returns different shapes/labels than the Node mappers expect, which would have forced a re-derivation of every field. Instead the provider uses **yfinance's own session layer** (`yfinance.data.YfData`: curl_cffi browser impersonation, cookie + crumb negotiation, consent handling) to call the same public Yahoo endpoints yahoo-finance2 calls (`v7/quote`, `v10/quoteSummary`, `v8/chart`, `ws/fundamentals-timeseries`, `v1/search`, `v1/finance/screener/predefined/saved`, `v6/recommendationsbysymbol`) and `yfinance.const.fundamentals_keys` for the statement field lists. Responses are normalised like yahoo-finance2 does (`{raw,fmt}` -> raw, empty `{}` -> None, epoch-second date fields -> datetime, `TotalRevenue` -> `totalRevenue`, `EBITDA` stays). Result: the mappers, builders and evidence are line-for-line ports. (This is the "call the underlying endpoint, same crumb flow" option from the brief, applied to every endpoint.)
- Blocking calls run in `asyncio.to_thread`, bounded by the same token bucket (YAHOO_RPS, burst 2x, 6 concurrent), per-call timeout (15 s), 3 retries with jittered backoff, session reset on crumb/cookie errors, circuit breaker (5 failures, 30 s), one `yahoo.blocked` log line per minute; 429/crumb exhaustion => `status:"unavailable"` envelopes (tests port Node's `production.test.js`).
- `YfData` HTTP status handling is explicit (404 => NOT_FOUND with Yahoo's description, 429 => RATE_LIMITED, 401/403 => AUTH_SESSION, 5xx => UPSTREAM).
- Ported: stats, statements (annual/quarterly, normalized/derived EBITDA, derived and reported EPS, discontinued-ops flag), about, fundamentals, chart (8 ranges, intraday session trimming in exchange tz), quotes batch, search (+cross-listing collapse, Tata hint), news chain (Yahoo, Google RSS behind `NEWS_GOOGLE_RSS`, Tavily), market indices/movers (US screener, India from Nifty 50 + Next 50 batch), peers from the universe lists (CSV loader + bundled fallback), legacy market endpoints.
- RSS: stdlib `xml.etree` (as instructed). Node's regex parser also tolerates malformed XML fragments; ElementTree does not (a malformed feed => no items, same as "no feed"). CDATA is pre-processed to match Node's entity decoding.
- **Verification:** `scripts/diff_backends.py` (7 symbols): 2304 fields identical, 0 within-rounding, 252 unavailable in both, 55 different, **all explained** in `Docs/history/PY_DATA_COVERAGE.md` / `PY_DIFF_REPORT.md`: (E1) Node pads the oldest statement periods with empty rows, Python omits them; (E2) Yahoo reports real zeros (e.g. `repaymentOfDebt`) which yahoo-finance2 turns into null, Python keeps the zero; (E3) time-dependent data (news, 24 h cached ratios in a long-running Node process, Yahoo updating EPS between calls). Peer lists are identical for all 7 symbols.

## Phase 4: hub, SSE, research, routes (done)
- `QuoteHub` (shared poll per symbol, batch 50, interval by market state, exponential backoff with jitter, stale flag, 30 s grace), `/api/quotes/stream` (retry/hello/quote/unavailable events, fixed-cadence heartbeat, per-IP and global caps, cleanup in the generator `finally`), research stages with real completion order (`asyncio.gather` over groups), abort on client disconnect (signal + task cancel), narrative cache by evidence hash, results cached only when the narrative validated, `RESEARCH_BUSY` caps, all `/api/*` routes of Node incl. legacy market endpoints, `/api/news/:company`, `/api/company/chart/:symbol`. Watchlist endpoints stay off (flag), as in Node (404).
- Decision: raw `StreamingResponse` instead of `sse-starlette`, for byte-for-byte parity of the event format (`\n` line endings, `retry:` first) and no extra dependency use; `sse-starlette` stays pinned but unused. `groq`/`google-genai` SDKs likewise unused (plain httpx).
- Contract suite against Python: **118/118**.
- Ported tests: 248 pytest in total at this point (infra 16, evidence/scorecard 32, narrative 37, LLM 13, RAG 20, provider logic 27, client/hub/SSE 24, news/search 14, universe/config 20, routes 27, Node-vs-Python conformance 18). `ruff check` clean.

## Phase 5: side-by-side verification (done)
- **Contract suite (`contract/`, 118 checks):** Python 118/118 on every full run. Node 118/118 on the first runs; in later runs Node failed `test_search_equities` once (Yahoo search returned an empty list to the Node process after many consecutive runs: upstream rate limiting, not a code difference; Python passed in the same minute).
- **Same-input conformance (`tests/test_logic_vs_node.py`):** 18 checks (9 input variants x evidence/scorecard/prompt/validation and Markdown/A4 HTML), exact equality. It found and fixed: `toFixed` vs `toLocaleString` rounding rules, JavaScript `-0`, Python 3.12 compensated `sum()`, JS number formatting in JSON.
- **Live data diff (`scripts/diff_backends.py`, 7 symbols):** 2304 fields identical, 0 within rounding, 28 different, 279 unavailable in both. All differences explained (E1 empty padding rows omitted, E2 reported zeros kept, E3 time-dependent data, E4 upstream rate limits during the test session). Peer lists identical for all symbols. See `Docs/history/PY_DIFF_REPORT.md` (every evidence item) and `Docs/history/PY_DATA_COVERAGE.md` (stats, statements, about, chart, search).
- **Browser regression against Python:** `frontend/e2e/with-api.mjs` (new; `API_URL=http://localhost:5001 node e2e/with-api.mjs final.mjs`) starts a second Vite dev server on :5175 with `VITE_API_URL` and stops only that server. `final.mjs` (now honouring `SHOTS_DIR`): **281/281 checks, 0 page errors, 96 axe runs without a serious/critical violation** (same as Node). Screenshots: `Docs/screenshots/py-final/`. Two harness details found on the way: an older dev server already occupied :5174 (the runner now refuses a busy port) and `forced.mjs` also honours `SHOTS_DIR`.
- **Forced LLM failure through the UI (Python):** (a) `LLM_DEBUG_FAIL=primary`: gemini-2.5-flash answered 503 x3, then `gemini-3.5-flash-lite` answered on its first attempt (8 claims, validated, no rejected); UI showed the narrative. (b) `LLM_DEBUG_FAIL=all`: 9 attempts (3 tiers x 3) -> `llm.all_tiers_failed`; UI showed the BUY verdict, "Narrative unavailable" and a Retry button, nothing cached. Log excerpt for (b): `Docs/history/m4-verification/py-forced-llm-failure-log.txt`; screenshots `Docs/screenshots/py-forced/`.
- **Coverage (pytest-cov, 267 tests):** overall 89 %. Pure-logic packages: evidence 98.7 %, narrative 97.5 %, scorecard 96.9 %, retrieval 95.2 %, rag 94.7 %, report 94.3 %, llm 91.9 %, providers 92.8 % (I/O layer tested with a fake session). Lowest: routes 75 % (legacy market endpoints and some error branches only exercised by the contract suite), config 78 %. `ruff check` clean.
- Live LLM use in this run: 1 narrative + 1 narrative-fallback + about 14 narrative/Ask calls from the full regression (4 symbols, Ask AI on AAPL and TMPV.NS) = roughly 20 generation calls; embeddings: Ask AI regression only.

## Phase 6: docs and cut-over preparation (done, nothing executed)
README "Python backend" section, `Docs/EXPLAIN.md` (stack table, code map, two new viva answers, "why Python"), `Docs/DEPLOY.md` appendix, `render-py.yaml` (Dockerless: `pip install -r requirements.txt`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers`, health check `/healthz`), `backend-py/.env.example`, `Docs/history/CUTOVER.md` (exact steps and rollback; **not executed**; `backend/` is byte-identical to tag `node-baseline`).

## What differs between the backends (and why)
| Difference | Why | Impact |
|---|---|---|
| Oldest statement columns that carry no data are omitted | yahoo-finance2 pads empty rows; Python only returns periods Yahoo has data for | UI shows fewer all-dash columns |
| Reported zero values are `0` (Node: `null`) | yahoo-finance2 drops raw 0; project rule is "zero only when the source says zero" | e.g. repaymentOfDebt 0 |
| Schema-error text in rejected-claim reasons | `jsonschema` messages vs ajv | cosmetic |
| `sources` order in news envelopes | completion order of parallel sources | none |
| Rate limit key behind a proxy | Render start command uses `--proxy-headers` | per-client limits instead of one shared bucket |
| Malformed RSS | ElementTree refuses malformed XML, Node's regex was lenient | a broken feed yields no items instead of partial items |
| `DATABASE_URL` optional | only the embeddings table uses Postgres | Render needs no DB |
| `ms` fields in logs | rounded to integers | none |

## Unverified
- Real Render/Neon/Vercel deployment of the Python service; Yahoo behaviour from a cloud IP (same risk as Node).
- Windows-only development: the code uses only portable stdlib/httpx/asyncio, but it was run on Windows 11 + Python 3.13 only.
- `yfinance`'s internal session handling can change between versions (pinned 1.8.0); a major yfinance change could break the transport layer. The raw endpoints are the same ones yahoo-finance2 uses.
- Hybrid (embedding) retrieval against Postgres (`asyncpg`) is tested with a fake pool only; Gemini embeddings were not called in this run.
- Load behaviour (hundreds of concurrent SSE clients) was not tested for either backend.

## Commands
```bash
# Node (reference)                          cd backend && npm ci && npm start                 # :5000
# Python                                    cd backend-py && python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt
#                                           CORS_ORIGINS=http://localhost:5173,http://localhost:5175 PORT=5001 .venv/Scripts/python -m uvicorn app.main:app --port 5001
# Tests                                     cd backend-py && .venv/Scripts/python -m pytest -q && .venv/Scripts/python -m ruff check .
#                                           cd backend && npm test && npm run lint
#                                           cd frontend && npm test && npm run lint
#                                           cd contract && BASE_URL=http://localhost:5000 ../backend-py/.venv/Scripts/python -m pytest . -q   (or :5001)
# Side by side                              python scripts/diff_backends.py
# Browser regression against either API     cd frontend && node e2e/final.mjs                                        (Node, :5173)
#                                           cd frontend && API_URL=http://localhost:5001 node e2e/with-api.mjs final.mjs   (Python)
```

## Cut-over (branch `cutover-python`, executed 2026-12-12)
Followed `Docs/history/CUTOVER.md` with these corrections and decisions:
- Safety: clean tree; tags `node-baseline` (before the port) and `node-final` (last Node state) exist; work on `cutover-python`.
- Folder swap done in the safe order: delete `backend-py/.venv` (venvs hard-code absolute paths) -> `git rm -r backend` + remove the leftover directory (node_modules, ignored files) -> `Move-Item backend-py backend` (a plain move, because `git mv` leaves ignored files such as `.env` behind) -> new venv in `backend/.venv` + `pip install -r requirements-dev.txt`. Verified: `backend/app/main.py` exists, no `backend/backend-py`, `backend/.env` (the Python backend's own, never read) is in place.
- **Decision (safety copy):** the old Node `backend/.env` was copied once, unread, to `D:\Downloads\uday projects\veracity-node-env.bak` (outside the repository) before deletion, because I could not verify without reading it that the new `.env` holds everything. Delete that file when you are satisfied.
- No `*.csv` index lists existed to move (the folder only had its README); `UNIVERSE_DIR` default is now `backend/config/universe`.
- Removed: `eslint.backend.config.mjs`, `contract/gen_logic_golden.js`, `contract/logic_golden.json`, `backend/tests/test_logic_vs_node.py`, `scripts/diff_backends.py`, the Node `render.yaml` (replaced by the Python one, `rootDir: backend`, `PYTHON_VERSION=3.13.11`), the test comparing the rules file with the Node copy. Kept: `contract/test_contract.py`, `contract/capture.py`, `contract/golden/*`, and the historical `Docs/PY_*` reports.
- `scripts/gen-scorecard-doc.js` -> `backend/scripts/gen_scorecard_doc.py`; its first output was byte-identical to the existing `Docs/SCORECARD_RULES.md`; then the three path references in the text were updated to the Python locations (6 changed lines).
- Dropped Node-only helper scripts that lived in the old `backend/scripts` (`eval-ask.js`, `check-report-numbers.js`, probes): their checks exist as pytest tests (RAG behaviour, report number checker); the probes were one-off investigations (available at tag `node-final`).
- Dependencies: an import scan (AST of `app/`) shows direct use of fastapi, starlette (via fastapi), httpx, jsonschema, yfinance, asyncpg (lazy) and uvicorn (server). Removed `sse-starlette`, `google-genai`, `pydantic-settings`, `cachetools`, and the direct pins of `pydantic`, `numpy`, `pandas` (they come with fastapi/yfinance). `asyncpg` was listed but never connected: the app now creates a lazy pool from `DATABASE_URL` in the FastAPI lifespan (optional; failures fall back to memory) with a test.
- Leftover scan (`git grep` for node/prisma/express/backend-py/yahoo-finance2): remaining mentions are (a) historical documents (`PY_*`, `CUTOVER.md`, `PYTHON_PORT_PLAN.md`, `OVERNIGHT_LOG.md`, `AUDIT_REPORT.md`, `PLAN_V2.md`, `DATA_COVERAGE.md`), (b) the `NODE_ENV` variable name (kept on purpose: the frontend e2e and the deploy files use it), (c) `node e2e/*.mjs` (the browser tests are Node scripts by design), (d) code comments explaining JavaScript-compatibility helpers and the migration. Comments that said "same as the Node backend" were reworded.
- Verification on the final tree (backend on :5000, frontend on :5173): pytest 249 passed (coverage 89 %, `ruff` clean); frontend vitest 44 passed, ESLint 0 errors; contract suite **118/118**; `e2e/final.mjs` **281/281**, 0 errors, 96 axe runs without serious/critical violations; forced LLM failure through the UI: primary down -> `gemini-3.5-flash-lite` answers (8 claims); all tiers down -> verdict + "Narrative unavailable" + Retry, nothing cached. No flaky failures this run.
