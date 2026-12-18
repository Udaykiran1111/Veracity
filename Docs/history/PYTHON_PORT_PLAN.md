# Python port plan (analysis only, nothing has been ported)

**Question:** should the backend be rewritten in Python (FastAPI + yfinance) while the React frontend and the API contract stay the same?

**Short answer:** it is feasible, but it brings no user-visible benefit today and carries real risk in the data layer. **Do it after the first deployment, not before**, and only if there is a concrete reason (course requirement, wanting pandas/ML tooling). If you do it, use the contract-test approach in section 8 so both backends can be checked against the same expectations.

All sizes below are measured from the repo as it stands (about 4,800 lines of backend JavaScript in `backend/src`, 203 tests in `backend/test`).

---

## 1. What exists today (inventory)

### 1.1 HTTP endpoints (the contract the frontend depends on)

| Method and path | Purpose | Notes for a port |
|---|---|---|
| `GET /healthz` | Liveness for Render and the wake-up banner | Must send CORS headers; placed before the rate limiter |
| `GET /` | Service info | trivial |
| `GET /api/quotes` | Batch quote snapshot | uses the quote hub |
| `GET /api/quotes/stream` | **SSE** live quotes | long-lived connection, heartbeat, per-IP caps |
| `GET /api/quotes/_stats` | Hub diagnostics | internal |
| `GET /api/stocks/:symbol/stats` | Header and key statistics (metric envelopes) | derived EPS, P/E etc. |
| `GET /api/stocks/:symbol/statements?type=&period=` | Income, balance, cash flow | field mapping heavy |
| `GET /api/stocks/:symbol/about` | Profile, officers | |
| `GET /api/stocks/:symbol/news` | Company news chain | Yahoo + Google RSS + Tavily |
| `GET /api/stocks/:symbol/peers` | Peers from the universe lists | CSV loader |
| `GET /api/stocks/:symbol/chart?range=` | OHLC series | 8 ranges, intraday timezone handling |
| `GET /api/stocks/:symbol/evidence` | Evidence items | no AI |
| `GET /api/stocks/:symbol/analysis` | Scorecard + narrative | calls LLM chain |
| `POST /api/stocks/:symbol/ask` | Ask AI (RAG) | refusal rules, retrieval, LLM |
| `GET /api/stocks/_universe` | Universe load status | |
| `GET /api/research/stream/:symbol` | **SSE** research stages and result | abort on disconnect, concurrency caps |
| `GET /api/research/:symbol` | Same as JSON | |
| `GET /api/report/:symbol` | Printable report (HTML/Markdown) | embedded fonts |
| `GET /api/company/search?q=` | Symbol search | |
| `GET /api/company/chart/:symbol` | Chart (older path) | |
| `GET /api/market/indices`, `/movers`, `/movers/list`, `/news`, `/news/feed`, `/overview`, `/snapshot`, `/trending`, `/earnings` | Home page data | movers need a screener |
| `GET /api/news/:company` | Company news (older path) | |
| `GET/POST/DELETE /api/watchlist` | Server watchlist | **feature flag, off in v1** |
| `GET /api/cache`, `/api/provider/stats` | Diagnostics | |

The frontend calls these paths and reads fields such as `data`, `status`, `provider`, `fetchedAt`, `asOf`. **The JSON shapes are the real contract**, not just the paths.

### 1.2 Modules and their Python equivalents

| Node module (lines) | Job | Python equivalent |
|---|---|---|
| `app.js`, `server.js` | App assembly, listen | FastAPI app, `uvicorn` |
| `config/index.js` (101) | Env parsing, production checks | `pydantic-settings` |
| `middleware/security.js` (80) | Headers, CORS allow-list, symbol validation, rate limit | Starlette middleware, `slowapi` or a small custom limiter |
| `lib/limiter.js`, `lib/errors.js`, `lib/logger.js`, `lib/rss.js` | Token bucket, error classes, logging, RSS parse | `asyncio` token bucket, exceptions, `logging`, `feedparser` or `xml.etree` |
| `providers/yahoo/client.js` (94) | Limiter, timeout, retries with jitter, breaker | `tenacity` or custom, `httpx` timeouts |
| `providers/yahoo/index.js` (412), `stocks.js` (186), `chart.js` (69), `mappers.js` (382) | Yahoo calls and **mapping to our metric envelopes** | `yfinance` (`Ticker.info`, `.history`, `.income_stmt`, `.balance_sheet`, `.cashflow`, `.news`, `Search`, `screen`) plus new mappers |
| `services/quoteHub.js` (170) | Poll Yahoo, fan out via SSE | `asyncio` background task + `sse-starlette` |
| `services/cache.service.js` (87), `cache/ttl.js` | TTL cache, single-flight `wrap` | `cachetools.TTLCache` + `asyncio` locks |
| `services/market.service.js`, `universe.service.js`, `config/universeLoader.js` | Indices, movers, peers from CSV | same logic; `csv` module |
| `services/companyNews.service.js`, `tavily.service.js` | News chain | `httpx` + Tavily REST |
| `services/evidence.service.js`, `evidence/build.js` (300), `model.js`, `tone.js` | Evidence items (~83) | straight translation to dicts or dataclasses |
| `scorecard/scorecard.js` (106) + `rules.config.json` | Rule engine | translation; **reuse the same JSON file** |
| `llm/chain.js`, `providers.js` | Gemini, Gemini lite, Groq with retries | `google-genai`, `groq` or `httpx` |
| `narrative/*` (schema, validate, numbers, untrusted, prompt) | Prompt, JSON schema, validator | `jsonschema`/`pydantic`; **regex-heavy validator needs careful port** |
| `retrieval/*`, `rag/ask.js` | BM25, optional embeddings, RRF fusion | `rank_bm25` is not identical to our tokenizer; port in-house BM25 (about 50 lines) or accept score drift |
| `report/*` | Markdown and A4 HTML, number checker | `jinja2` or string templates |
| `services/research.service.js` | Orchestrates stages, caching, abort | `async` generator feeding SSE |
| Prisma (`Company`, `Report`, `Watchlist`, optional embeddings table) | Optional Postgres | SQLAlchemy or `asyncpg`; **Prisma migrations would need replacing** (Alembic) |

The frontend, `rules.config.json`, `Docs/` and `e2e/` need no changes.

---

## 2. What the 203 tests would become

The tests use Node's built-in runner with injected fakes for Yahoo and the LLM providers. A Python port would use `pytest` with `pytest-asyncio` and `respx`/fakes.

| Node test file(s) | Tests | Python outcome |
|---|---:|---|
| `scorecard`, `evidence`, `narrative`, `rag`, `report`, `research`, `llm` | 94 | Port almost one-to-one. They test pure logic with fake inputs. **Highest value, easiest to port** |
| `client`, `provider`, `mappers`, `chart`, `stocks`, `freshness`, `quotehub`, `cache` | 55 | Port, but the **mapper tests must be rewritten** because yfinance returns different shapes than `yahoo-finance2`; fixtures in `test/fixtures` have to be regenerated |
| `stocksroutes`, `analysisroutes`, `sse`, `security`, `production`, `config` | 26 | Rewrite using FastAPI `TestClient`; SSE tests need an async client |
| `search`, `news`, `universe`, `universeloader` | 28 | Port; RSS and CSV handling are simple |

Roughly **40% of the tests move almost unchanged, 35% need moderate rewriting, 25% are rewritten from scratch** around the new data shapes.

The frontend tests (44 Vitest) and the browser regression (281 checks) stay as they are and become the **acceptance test** for the port: if `e2e/final.mjs` passes against the Python backend, the contract holds.

---

## 3. Effort estimate (honest)

These are for the agent working in this repo with you reviewing.

| Phase | Agent time | Your review time |
|---|---:|---:|
| 0. Contract capture (record real responses from the Node backend for 6 symbols, write contract tests) | 3 to 4 h | 1 h |
| 1. Skeleton: FastAPI app, config, security, cache, limiter, errors, health | 3 to 4 h | 1 h |
| 2. Yahoo provider with yfinance, mappers, statements, chart, search, movers | **8 to 12 h** | 2 to 3 h |
| 3. Quote hub and both SSE endpoints | 3 to 4 h | 1 h |
| 4. Evidence, scorecard, narrative validator, LLM chain, research service | 6 to 8 h | 2 h |
| 5. Retrieval, Ask AI, report | 4 to 5 h | 1 h |
| 6. News chain, universe, peers, market page | 3 to 4 h | 1 h |
| 7. Tests port and gap fixing (pytest, coverage back above 80%) | 5 to 7 h | 1 to 2 h |
| 8. Browser regression against the Python backend, fixes | 3 to 5 h | 1 to 2 h |
| 9. Deployment (Render Python service, env, healthz), docs | 2 to 3 h | 1 h |
| **Total** | **about 40 to 55 h** | **about 12 to 16 h** |

The widest uncertainty is phase 2. If yfinance returns something materially different for Indian tickers or statements, expect the upper end or beyond. These are estimates, not measurements; I have not prototyped any of it.

---

## 4. Risks

### 4.1 Yahoo field differences (biggest risk)
- `yahoo-finance2` returns Yahoo's JSON objects with camelCase fields (`totalRevenue`, `trailingEps`). `yfinance` returns pandas DataFrames with different labels (`Total Revenue`, `Diluted EPS`) and, depending on version, can differ in which rows exist for a company.
- Several items in our evidence are **derived** (EPS TTM, EBITDA TTM, margins, growth). The logic depends on which raw fields exist and when they are null. A different source can silently change a value or turn a value into "unavailable".
- Quarterly and annual statement row names differ for banks and Indian companies.
- Currency and time-zone fields (exchange time zone, `regularMarketTime`) need to be rechecked per exchange.

### 4.2 Derived EPS / EBITDA logic
This is the code most likely to produce **plausible but wrong** numbers after a port. Mitigation: compare Python and Node outputs on a fixed symbol set (AAPL, MSFT, NVDA, JPM, TMPV.NS, RELIANCE.NS, HDFCBANK.NS) and require equal values within rounding, or a documented, explained difference.

### 4.3 SSE
FastAPI supports SSE via `sse-starlette` or streaming responses. Things to re-verify: heartbeat, `retry:` field, client disconnect detection (we abort the research run when the browser leaves), per-IP and global connection caps, and proxy buffering on Render.

### 4.4 Rate limits and Yahoo blocking
- yfinance uses its own session handling (cookies, crumb, `curl_cffi` in recent versions). Our limiter, breaker and "unavailable" mapping would be rebuilt around it.
- It is **not safer** than `yahoo-finance2`; both are unofficial. Cloud IPs (Render) may be blocked in either case. This risk exists regardless of language and is a reason to deploy first and measure.

### 4.5 LLM chain
Official Python SDKs exist for Gemini and Groq, so this part is low risk. The retry, backoff, abort and "never throws raw errors" behaviour must be re-implemented and re-tested. The validator regexes (numbers, advice, prediction, injection) must give the same decisions; port them with their test cases first.

### 4.6 Deployment on Render
- Python web service with `uvicorn`; cold start is similar to Node (free tier sleeps).
- pandas and numpy make the build slower and the image larger.
- Prisma is Node-only. The Postgres schema and migrations would have to move to Alembic, or the optional database features be re-scoped.
- `render.yaml` and `Docs/DEPLOY.md` need rewriting; `/healthz` and CORS rules stay.

### 4.7 Other
- Concurrency model differs (single event loop in both, but blocking yfinance calls need `run_in_executor`/threads or the event loop stalls).
- Behaviour drift in small things: number rounding, locale formatting (done in the frontend, so fine), ordering of fields.
- Time cost and review load for no new feature.

---

## 5. What a port would gain, and lose

**Gains:** pandas/numpy available for future analysis (for example back-testing the rules); one language if your course is Python-based; yfinance has a large community.

**Loses or risks:** about 40 to 55 hours and a fresh round of data-shape bugs; a tested, working Node backend (203 tests, 97% coverage on core logic, a full browser regression) is replaced by something untested.

There is **no user-facing reason** to port. The app already works for the evidence, scorecard and AI parts, which are the language-independent value.

---

## 6. Recommendation: before or after the first deployment?

**After.** Reasons:

1. The biggest unknown is whether Yahoo works from a cloud IP at all. Finding that out with the existing, tested backend takes one afternoon and informs the port.
2. A deployed Node version is a working fallback and a reference for contract tests.
3. Porting before deployment mixes two risks (new language, new hosting), so a failure would be hard to diagnose.

Condition for doing the port at all: a concrete need (course or employer expects Python, or you want data-science features). Otherwise the time is better spent on the listed open items: independent evaluation of the rules, persistent snapshots and the official index lists.

---

## 7. A cheaper alternative

If the only goal is "Python in the stack", add a **small Python sidecar** for one self-contained job, for example back-testing the scorecard against historical prices with pandas, and leave the web backend in Node. That gives Python experience with about 8 to 12 hours of work and no change to the contract.

---

## 8. Safe migration approach (if you go ahead)

1. **Branch.** Create `python-backend` from `main`. Put the new code in `backend-py/` and leave `backend/` untouched until cut-over. Never delete the Node backend in the same change that introduces the Python one.
2. **Freeze the contract.** Write a script that calls the running Node backend for a fixed symbol list and stores responses (with timestamps and volatile fields stripped) as JSON "golden" files.
3. **Contract tests that run against both backends.** One test suite (pytest or a Node script) takes a base URL and asserts for each endpoint:
   - HTTP status and required fields;
   - field types and units (for example `marketCap.unit == "currency"`);
   - `null` plus a reason, never `0`, for missing data;
   - SSE stage order for research (`validated ... done`);
   - error shape `{success:false, code, message}`;
   - for stable data (past statements, historical chart), values equal within rounding.
   Run it against Node (must pass today) and against Python (the target).
4. **Port in the order of lowest risk first:** scorecard and `rules.config.json`, validator, retrieval, report (pure logic, tests port directly); then the provider and mappers (highest risk, compare against golden files); then SSE.
5. **Run both side by side.** Different ports (5000 Node, 5001 Python). Point the frontend at either with `VITE_API_URL`. Run `e2e/final.mjs` against each.
6. **Diff report.** For the fixed symbols, produce a table of every evidence item with Node value, Python value and difference. Review it manually before any cut-over.
7. **Cut-over only when:** contract suite green on both, browser regression green on Python, diff report reviewed, deployment smoke test passed. Keep the Node backend for one release as a rollback.
8. **Keep secrets and rules the same:** same `.env` keys, same `rules.config.json`, same prompts. Any threshold change is a separate commit.

---

## 9. Open questions for you

- Is Python required by a teacher or employer, or is it a preference?
- Is the Node backend going to be deployed first (recommended)?
- Do you want the sidecar alternative in section 7 instead of a full port?
