# VERACITY — Phase 1 Audit Report

Date: 2026-12-11. Scope: read-only audit (no project code changed; only this file was added).
Method: installed deps already present; started backend (`node src/server.js`, port 5000, Postgres up) and frontend (Vite, 5173); hit real endpoints for Apple (AAPL), NVIDIA (NVDA), Microsoft (MSFT), Tata Motors (TMPV.NS), an invalid ticker; ran lint and build; took headless Edge screenshots. Both servers were stopped afterwards.

**Not verified (be aware):** the UI was inspected by 3 headless screenshots (charts rendered blank there — later confirmed a headless-timing artifact; charts render fine in a real browser) and by code reading. I did not click through every tab. Gemini returned HTTP 503 during every research run, so I **never saw a successful AI recommendation**; the AI prompt/schema was audited from code only.

---

## 1. Executive summary

**Honest overall completeness: ~35%** as a *trustworthy* product (≈60% of the screens/endpoints exist; much of what exists violates the spec's core promise).

| Area | Est. % | One-line verdict |
|---|---|---|
| Project structure / data flow | 65 | Working Express + LangGraph + Prisma + React app; "FMP" service is actually a Yahoo adapter |
| Spec feature coverage | 50 | 9 of 12 v1 features exist in some form; report download, true streaming, TTL caching are weak/missing |
| **AI & evidence integrity** | **10** | **Fails the spec's central requirement** (fabricated data everywhere) |
| Backend quality | 40 | Works, but no retries on LLM, failures cached, no validation, no tests |
| Frontend / UX | 40 | Many pages, but not terminal-like, fake charts/sparklines, no SSE UI, no disclaimer |
| Security / config | 25 | TLS verification globally off, wide-open CORS, prompt injection unmitigated |
| Code health / ops | 20 | 0 tests, 64 lint errors, no README, many stray debug scripts/logs |

### Top 5 risks
1. **Fabricated data presented as research.** Hardcoded scores, invented bull/bear price targets, templated SWOT, hardcoded "PASSED" due-diligence items, hardcoded ESG scores, and *mock news with fake URLs* when Tavily fails. Directly violates the "never fabricate" rule.
2. **Failed AI results are cached for 24h.** A Gemini 503 produced `HOLD / confidence 0 / "AI analysis temporarily unavailable"`, which was saved to Postgres and the in-memory cache and then served as the research report (reproduced; see B1).
3. **Wrong core financials.** AAPL revenue = 0, EPS = 0, insider/institutional ownership = 0, `revenueGrowing:false`, because Yahoo field mapping is wrong and zeros are used as "missing". Zeros then feed the score and the LLM.
4. **Security posture.** `NODE_TLS_REJECT_UNAUTHORIZED=0` set globally in `server.js:1`; `cors()` fully open; user text and scraped news go straight into LLM prompts.
5. **No automated tests, no README, 64 frontend lint errors**, so none of the above is guarded against regressions.

---

## 2. Project map

**Stack:** Backend Node 24 / Express 5 / Prisma 6 + PostgreSQL / LangGraph (`@langchain/langgraph`) / `@google/genai` (Gemini 2.5 Flash) / `yahoo-finance2` / Tavily news (axios). Frontend: React 19 + Vite 8 + Tailwind 3 + shadcn/radix + Recharts + react-query + react-router 7.
**Run:** `backend: npm run dev` (nodemon) and `frontend: npm run dev`; root `run-app.js` spawns both. No documented setup. Env: `backend/.env` = `DATABASE_URL, PORT, FMP_API_KEY (unused by real code path), GEMINI_API_KEY, TAVILY_API_KEY`; `frontend/.env` = `VITE_API_URL`. `.env` files are gitignored (not a git repo yet, so nothing is actually tracked/protected).
**Data sources:** Yahoo Finance via `yahoo-finance2` (wrapped in `services/fmp.service.js`, which fakes FMP-style endpoints — the name and the `meta.source: "Financial Modeling Prep + Tavily + Gemini"` string are wrong/misleading), Tavily (news), Gemini (reasoning), Postgres (report cache, watchlist).
**Flow:** search `/api/company/search` → page `/company/:ticker` → `GET /api/research/:symbol` → memory cache → Postgres (24h) → LangGraph: 23 *sequential* nodes (`graph.js`), only the last node calls Gemini once → JSON response (~90–120 KB) cached.
**Timing observed:** cold research 14.5–16.2 s; cached 0.03 s.

---

## 3. Feature checklist

| Feature | Status | Evidence | Effort |
|---|---|---|---|
| Company search & validation | PARTIAL | Apple/Tata/NVIDIA return results, but results include futures (`SAAPL=F`), CDRs, and a blank junk row `{exchange:"",sector:"",industry:""}`; "Tata Motors" returns only the post-demerger entities. Invalid ticker → HTTP **500** `"Failed to fetch financial data"` instead of 404 | S |
| Company profile | DONE (data) | `/profile/AAPL` returns name/description/sector from Yahoo | S |
| Historical stock performance | PARTIAL | 5y daily closes in `overview.chart` (price only, no volume/OHLC). Frontend **1D range is fabricated** with `Math.sin`+`Math.random` (`Stock.jsx:20-37`, `Overview.jsx:114`) (the earlier note about an undefined `previousClose` was wrong) | M |
| Financial statement analysis | BROKEN | AAPL `revenue:0`, `eps:0`, `interestExpense:0` (`fmp.service.js:401,657` read `totalRevenue` which Yahoo statements don't provide); empty statements replaced by zero-filled "mock" records (`financial.service.js:52-77`) | M |
| Recent news analysis | PARTIAL / UNTRUSTWORTHY | Real Tavily articles when key works. On *any* failure returns fabricated headlines with real-looking URLs (reuters/bloomberg) (`tavily.service.js:17-48, 57, 95`). "Sentiment" is a 10-keyword counter (`nodes.js` news_sentiment_agent); score default 80 hardcoded in `scoring.js` | M |
| Risk assessment | PARTIAL | LLM risks (never seen working); fallback is a 2-rule template plus generic text "Exposed to general economic sector rotations" (`nodes.js` risk_agent). No lawsuits/regulatory search | M |
| Competitor overview | PARTIAL | AAPL "peers" were `AAPL.TO` (its own CDR) etc.; TMPV.NS peers = `[]` | M |
| AI investment recommendation | BROKEN | Gemini 503 → silent `HOLD`, confidence 0, cached. No retry/backoff, no schema validation. Prompt asks the model for `entryPrice, stopLoss, targetPrice, fairValue, nextQuarter growth` — i.e. **price predictions**, which the spec forbids | L |
| Downloadable research report | MISSING | `/api/report/:symbol` returns JSON only; no PDF/HTML/MD download, no frontend button (grep: no download code) | M |
| AI Advisor chat | PARTIAL | Works (AAPL answer returned, grounded-ish, cited evidence). But on Gemini error it returns **canned rule-based text** ("Balance sheets demonstrate adequate interest covering ratios…") with `error:false` (`advisor.js` catch block). Seen answer: "annual revenue as 0 due to reporting constraints" — the model rationalised our bad data | M |
| Cached reports with TTL | PARTIAL | Memory TTL 30 min + Postgres 24h, for the *entire* blob. Spec asks financials longer, news/prices fresh — not implemented; stale prices/news up to 24h; failed AI cached (B1); `cache` key and DB are unbounded | M |
| Progress streaming (SSE) | BROKEN (fake) | `/api/research/stream/:symbol` emits "validated" and "research_started" **immediately**, then waits for the whole 15 s run, then "completed" + result (`research.controller.js`). Real stages not reported. Frontend never uses `EventSource` (grep: zero hits) | M |
| Ownership structure | PARTIAL | Shareholders page exists; AAPL `insiderOwnership/institutionalOwnership/floatOwnership = 0` (wrong; `fmp.service.js:442`); TMPV.NS empty | M |
| Explainability (stage-by-stage evidence in UI) | MISSING | No evidence drawer, no source/timestamp per number, no "why" panel linking to evidence; the research payload has no evidence ids at all | L |
| Disclaimer | PARTIAL | Only a string inside the JSON report; **none visible in the UI** | S |
| Excluded features (must not exist) | VIOLATION | Watchlist CRUD (backend `watchlist.*`, DB model, sidebar), "Sign In" button and `AuthContext`, avatar "S" present | S (remove/hide) |

---

## 4. AI & evidence integrity (most important)

| Requirement | Result |
|---|---|
| LLM only reasons over collected data | **FAIL.** Prompt is told "CFA-level analyst", must "provide a definitive BUY/HOLD/SELL" and entry/stop-loss/target prices; no instruction to refuse on missing data. Also fed the hardcoded `scores` object as if it were evidence |
| No invented numbers | **FAIL (deterministic code, not even LLM):** `scoring.js:51-61` valuation=82, management=90, innovation=95, competitivePosition=90, newsSentiment=80, aiConfidence=92 are constants and averaged into `investmentScore` (AAPL 73, Tata 62). `nodes.js` bull/bear agents: target = price×1.25 / ×0.75 with "probability 35%/20%" invented; SWOT strengths/weaknesses are boilerplate; due-diligence "PASSED" items hardcoded; executive summary is a fixed sentence; `fmp.service.js:304` ESG 78/82/88 hardcoded (so every company gets the same ESG score) and shown in UI; analyst `rating || "HOLD"`, `currentRatio || 1`, `price || 100` defaults |
| Claims trace to evidence (source, timestamp, value) | **FAIL.** No evidence model exists. Articles have URL/date but nothing links reasoning ↔ evidence |
| Missing data shown as "unavailable" | **FAIL.** Pervasive `|| 0` / mock records; zero is indistinguishable from missing. News failure returns fake articles; AI failure returns a plausible-looking HOLD |
| Disclaimers / no price prediction | **FAIL** in UI; prompt actively asks for targets and "expectedReturn" |
| Structured prompts / validated outputs | **PARTIAL.** JSON mime type + a schema in the prompt, but JSON.parse only; no Pydantic/zod validation, no clamping (e.g. recommendation enum, confidence range), no retries |
| Determinism | **FAIL.** No temperature set; 23 nodes but 22 are pseudo-"agents" (plain functions, no LLM) that mostly produce template text; only one LLM call |
| Indian vs US tickers | **PARTIAL.** `.NS/.BO` resolve and prices are in INR for TMPV.NS, and the prompt mentions suffixes; but fiscal values aren't labeled with currency/units in the payload (e.g. `marketCap: 982083895296`, no currency field in `company`), and the Tata demerger (TMPV/TMCV) isn't flagged. Peer discovery returns nothing for Indian names |
| Prompt injection | **FAIL.** Tavily page text (`content`) and the free-form chat question are concatenated into prompts with no delimiting/sanitising |

---

## 5. Bugs found

| ID | Sev | Description | Repro | Location |
|---|---|---|---|---|
| B1 | **P0** | LLM failure is cached as a valid report for 24h (DB) / 30 min (memory). Verified: after Gemini 503, AAPL report in DB has `ai.error:true`; `/api/report/AAPL` serves "AI analysis is temporarily unavailable" with `HOLD/0` | `GET /api/research/AAPL` during a Gemini outage, then again | `research.service.js:43,204`, `advisor.js:~320` |
| B2 | **P0** | Mock news with fake headlines/URLs on any Tavily error or missing key | Remove `TAVILY_API_KEY` or break network | `tavily.service.js:17-48,57,95` |
| B3 | **P0** | Fabricated scores / bull-bear targets / SWOT / checklist / ESG (see §4) | `GET /api/research/AAPL` → `scores`, `ai.bullExtended`, `esg` | `scoring.js:51-61`, `nodes.js` (swot, bull, bear, checklist, exec summary), `fmp.service.js:304` |
| B4 | **P0** | Revenue/EPS/ownership return 0 for AAPL; derived growth flags wrong | `GET /api/research/AAPL` → `financials.summary.revenue = 0` | `fmp.service.js:401,442,657`, `financial.service.js:52-77` |
| B5 | **P0** | Chat falls back to canned analyst text and reports `error:false` | Break `GEMINI_API_KEY`, POST `/api/chat` | `advisor.js` answerQuestion catch |
| B6 | P0 | 1D chart is synthetic random data presented as real intraday prices (correction: `previousClose` is declared at `Stock.jsx:72`; no crash — verified in Playwright) | Stock tab → 1D | `Stock.jsx:20-37`, `Overview.jsx:114` |
| B7 | P1 | Fake SSE: stages are not real, no frontend consumer | `curl -N /api/research/stream/MSFT` | `research.controller.js` |
| B8 | P1 | Invalid ticker returns 500; search returns blank junk row and futures/derivatives | `profile/ZZZZQQ`, `search?q=Apple` | `company.controller.js`, `fmp.service.js` search |
| B9 | P1 | No retry/backoff on Gemini 503 (all 3 runs hit it); Yahoo retry only for cookie errors | Run research | `advisor.js` |
| B10 | P1 | Competitor discovery returns the stock's own CDR / empty for Indian names | AAPL, TMPV.NS | `competitor.service.js`, `fmp.service.js ~740-760` |
| B11 | P1 | Landing page index sparklines are static hardcoded polylines, not data | `GlobalMarkets.jsx:5-25` | frontend |
| B12 | P1 | Landing "Top movers" list is randomly shuffled each render | `TopMovers.jsx:62` | frontend |
| B13 | P2 | `meta.source` says "Financial Modeling Prep" though data is Yahoo; `FMP_API_KEY` unused | any response | `research.service.js`, `config/fmp.js` |
| B14 | P2 | Frontend `lint`: 64 errors (unused vars, impure render, setState in effect) | `npm run lint` | frontend |
| B15 | P2 | 23 LangGraph nodes run strictly sequentially (cold run ~15 s) although profile/financials/news/competitors are independent | — | `graph.js` |
| B16 | P2 | Landing page is light theme, company pages are dark; inconsistent | screenshots | frontend |

---

## 6. Backend quality (summary)
- **API:** unversioned REST, `{success,...}` envelope, inconsistent (`/api/company/research/:symbol` and `/api/research/:symbol` both exist). No input validation (symbol regex, question length). No rate limiting. CORS open.
- **Errors/retries/timeouts:** Axios timeouts 10–30 s; LLM has no timeout/retry; errors swallowed into defaults in every node.
- **Caching:** in-process `Map` + Postgres blob; no per-section TTL, no invalidation, unbounded memory, no stale-while-revalidate, no negative caching rules.
- **Modularity:** a data-source interface does not exist; services call the Yahoo adapter directly (`fmp.service.js` 770 lines mixes search, quotes, statements, peers, movers). Adding a source = touching many files. Controllers contain business logic (`company.controller.js` 429 lines).
- **Logging:** `console.log` only; stray `.log` files, `{` junk file, `test_*.js` scripts and JSON dumps in the repo.
- **Concurrency:** ownership data, financials, news fetched sequentially; no `Promise.all`.
- **DB:** Prisma schema OK for v1; `fullData` as a string blob; `Watchlist` model is out of scope.

## 7. Frontend & UX vs design direction
Seen in screenshots: company page is dark/monospace-ish with a sidebar and "Research Console" chat — closest to the target; landing page is light, card-based (Google Finance-like). Gaps:

| Design item | Status |
|---|---|
| Dark default + light toggle | PARTIAL — `ThemeToggle` exists; landing light, company dark, inconsistent |
| Quote strip (price, chg, vol, mkt cap, 52w, P/E) | PARTIAL — in header block, not as a strip; unverified per field |
| Interactive chart 1D…Max w/ volume | PARTIAL — no volume, 1D fake |
| Tabs: Overview/Financials/News/Risks/Competitors/Ownership/**Recommendation/Report/Ask AI** | PARTIAL — has Overview, Financials, Stock, News, Competitors, Shareholders, Risks, ESG; **no Recommendation, Report, or dedicated Ask AI tab** (chat is a side console) |
| Live step checklist for research progress | MISSING |
| Verdict badge + confidence + "Why" with evidence links | MISSING (no verdict component) |
| Always-visible disclaimer | MISSING |
| Evidence/source drawer on every number | MISSING |
| Tabular numerals, green/red only for P/L, arrows/signs | PARTIAL — mono font used; arrows seen on some deltas |
| `/` focuses search, tab shortcuts | MISSING (no keydown handler found) |
| Skeletons / empty / error states | PARTIAL (`Loading.jsx`, `Error.jsx`, `skeleton.jsx` exist; consistency unverified) |
| Responsive / a11y | NOT VERIFIED — not tested |
| Bundle | single JS chunk >500 kB (Vite warning) |

## 8. Security & config
- `NODE_TLS_REJECT_UNAUTHORIZED = "0"` unconditional in `server.js:1` (and again in `fmp.service.js:8`, Tavily agent `rejectUnauthorized:false`) → MITM risk for API keys/financial data.
- `cors()` allows all origins; no helmet, no rate limit → anyone can burn the Gemini/Tavily quota via `/api/chat` and `/api/research/*`.
- Real API keys exist in `backend/.env` (gitignored, but the folder is not under git and has been shared on disk; rotate if the folder was ever zipped/shared). Not printed in this audit.
- Prompt injection: scraped article content + user question unfiltered in prompts; no output guardrails.
- `symbol` params unvalidated (used in Prisma by parameter — safe from SQLi — but passed to Yahoo and prompts).

## 9. Code health & ops
- Tests: **none** (no `test` script; `test-*.js` files are ad-hoc scripts). Frontend lint 64 errors; build passes.
- No README (root/backend); only Vite boilerplate in `frontend/README.md`. `frontend/dist`, logs, `server-runner.log`, `test_output.json` etc. should not be in the repo.
- Dead/duplicate: empty `config/gemini.js` and `config/tavily.js`; `intelligence/state.js` unused by annotation; two research routes; `jsconfig.json` at root; `run-app.js`/`run-servers.js`/`run-node.bat`.
- No TypeScript/schemas; no CI; not a git repository.

---

## 10. Gap analysis vs spec (summary)
Spec pillars → current state: **Accuracy** ✗ (wrong/zeroed core numbers), **Transparency** ✗ (no evidence trail), **Explainability** ✗ (stages invisible, no "why"), **Professionalism** ◐ (partially terminal-like), **Performance/caching** ◐ (works, but not tiered and caches failures). Product identity ("not predict prices") is violated by the prompt and bull/bear targets.

## 11. Prioritized roadmap

**P0 — broken or untrustworthy (do first)**
1. Remove all fabricated data: constants in `scoring.js`, bull/bear targets, template SWOT/checklist/exec summary, hardcoded ESG, mock news, canned chat fallback, `|| 0` / `|| "HOLD"` defaults → use explicit `null` + "Data unavailable" (S–M).
2. Never cache failed/partial AI or data results; mark sections `status: ok|unavailable|error` (S).
3. Fix Yahoo field mapping (revenue, EPS, ownership, interest expense) and add unit/currency fields; verify against 3+ tickers (M).
4. Introduce an **evidence model** (`id, source, fetchedAt, field, value, unit, currency`) and make the LLM output reference evidence ids; validate with a JSON schema (zod/ajv), reject unreferenced claims, set temperature low, add retry/backoff/timeout (L).
5. Rewrite the prompt: evidence-only, "insufficient data" allowed, no price targets/predictions, injection-resistant delimiters (M).
6. Enable TLS verification; restrict CORS; validate inputs; basic rate limiting (S).
7. Remove fake 1D chart (fetch real intraday) (S).

**P1 — spec-required but missing**
8. Real SSE stages (profile→financials→prices→news→competitors→risk→recommendation) with per-stage payloads, and a frontend step-checklist (M).
9. Per-section TTL cache (financials ~24h+, prices/news minutes) and a "generated at / age" indicator (M).
10. Downloadable report (PDF or HTML/MD from server) + Report tab (M).
11. Recommendation tab (verdict badge, confidence, Why panel with evidence links) and Ask-AI tab; persistent disclaimer (M).
12. Search cleanup (equities/ETFs only, dedupe, 404 on invalid), peer discovery for Indian tickers, parallelise graph nodes (M).
13. Remove excluded features (watchlist, sign-in/avatar) from UI/API (S).
14. Backend tests (evidence pipeline, cache TTL, API contract) + frontend lint clean (M).

**P2 — design/polish:** unify dark-default theme with light toggle; quote strip; chart with volume and full range set; evidence drawer on every number; keyboard shortcuts (`/`, tab keys); skeletons/empty/error states; code-split bundle; a11y and responsive pass.

**P3 — future:** pluggable data-source interface (SEC/EDGAR, NSE/BSE filings), earnings-call analysis, multi-company comparison, auth/portfolio (explicitly deferred by spec).

## 12. Open questions for you
1. **LLM provider:** keep Gemini 2.5 Flash? It returned 503 on 100% of my runs today. Okay to add a fallback model/provider (e.g. Claude) — this would be a new dependency/cost, so I'm asking first.
2. **Data source:** Yahoo (unofficial `yahoo-finance2`) is flaky and field-incomplete (revenue/EPS). Are you open to a paid or keyed source (FMP, which you already have a key for but code doesn't use; or Alpha Vantage/Finnhub/EODHD for India)? Free-only is possible but weaker.
3. **Watchlist/Sign-in:** spec excludes them but they exist. Delete or just hide?
4. **Report format:** PDF (adds a dependency like puppeteer/pdfkit) or HTML/Markdown download?
5. **Tata Motors:** the demerger yields TMPV/TMCV; should search guide the user between the two?
6. **Is this folder going into git?** It is not a repo; I'll `git init` before Phase 3 commits if you agree, and ensure `.env`, logs, and `dist` are ignored.
7. **Rotate keys?** If this folder was ever shared or backed up, rotate the Gemini/Tavily/FMP keys.
8. Single-language UI/currency display preference for INR vs USD (show native currency only?).

---

## 13. Status update after M0 + M1 (2026-12-11)

Legend: FIXED = verified by running it; OPEN = not done; PARTIAL = improved, still wrong/incomplete.

| Bug | Status | Evidence / note |
|---|---|---|
| B1 failed AI result cached 24h | **FIXED** | Incomplete reports (AI/news/financials/competitors unavailable) are returned but never cached (`meta.cache = SKIPPED_INCOMPLETE`, seen live); old snapshots ignored by payload-version gate. Chat/news failure responses also uncached. Per-type TTL design is still open (M2 T2.8) |
| B2 mock news | **FIXED** | `_getMockNews` deleted; bad key -> `{status:"unavailable",reason:"... (401)"}`, no key -> "not configured" (both run) |
| B3 fabricated scores/targets/SWOT/checklist/ESG | **FIXED** | scoring.js and 18 pseudo-agents deleted; hardcoded ESG, fallback movers/earnings/trending companies with made-up prices, stock news photos, hardcoded peer fallback and templated "Executive Highlights" removed. Marker scan of live AAPL/TMPV.NS payloads: none found |
| B4 revenue/EPS/ownership = 0 | **FIXED (with a source limit)** | Revenue now from Yahoo `operatingRevenue` (AAPL 478.83B), ownership from `insidersPercentHeld`/`institutionsPercentHeld` (AAPL 1.69% / 66.54%). **Period EPS is not provided by Yahoo's statement endpoint -> null**; only TTM EPS (quote statistics) is shown, labelled TTM |
| B5 canned chat fallback | **FIXED** | broken Gemini key -> HTTP 503 `analysis_unavailable`; UI shows "Analysis unavailable — retry" |
| B6 fake 1D chart | **FIXED** | real regular-session OHLCV + volume for all 8 ranges; AAPL 1D bar volumes sum 12,176,843 vs quote 12,177,539. Root cause: old `getChart` used an unsupported `range` option so 1D/5D always returned [] |
| B7 fake SSE | OPEN | M5 |
| B8 500 on invalid ticker, junk search rows | OPEN | M2 T2.9 / M3 T3.2 |
| B9 no retry/backoff on Gemini 503 | OPEN | Gemini returned 503 again on every narrative call today; handled honestly ("unavailable") but not retried — M4 T4.4 |
| B10 peers (AAPL -> AAPL.TO, none for .NS) | OPEN | M3 T3.8 |
| B11 hardcoded sparklines | **FIXED** | removed (landing index cards, movers, peer cards, Nifty sector panel with static values) |
| B12 random-shuffled "Most Active" | **FIXED** | now the real Yahoo `most_actives` screener |
| B13 wrong `meta.source` | **FIXED** | "Yahoo Finance + Tavily + Gemini" |
| B14 frontend lint 64 errors | PARTIAL | 35 remain (mostly shadcn `ui/*` react-refresh rule, `CompanyLayout` 3, `LandingPage` 4, `GlobalMarkets`/`TopMovers`/`HeroSearch` 1 each). Target 0 in M7/T7.2 |
| B15 sequential 23-node graph | PARTIAL | now 5 real nodes (still sequential); statements fetched in parallel; full parallel pipeline in M5 |
| B16 split light/dark theme | OPEN | M3 |

New issues found while fixing (not in the first audit):
- Stats grid invented values: Open/High/Low = price x0.98/1.01/0.97, 52-week range = x1.15/x0.82, and the header printed *wall-clock* time as "Closed:" (FIXED: real fields or N/A).
- Company "Research Console" chat read a non-existent `data.reply` and printed a fabricated "Model caches show ... robust fundamentals" message on failure (FIXED).
- Insider-transactions mapper labelled non-sale transactions as "Sold 0" (FIXED: shows real shares + Yahoo's transaction text).
- DB "emergency fallback" in company controllers silently served stale/old-format snapshots (FIXED/removed).
- Shareholders page crashed on null share counts after the null refactor; caught by the browser regression run and fixed.
- `NODE_TLS_REJECT_UNAUTHORIZED=0` is still set in `server.js`/`fmp.service.js` (OPEN, M2 T2.2). Tavily client no longer disables verification itself.
- Clearbit logo URLs (`logo.clearbit.com`) fail to resolve (ERR_NAME_NOT_RESOLVED seen 5x per page) — logos need another source (M3).
- Landing "AI Insights" calls the LLM on every page load (cost; not cached) — M3.
- Third-party news text can contain price forecasts (e.g. a news article quoting "-12.64% over three months"); it is attributed news, but the narrative layer must not repeat it (M4 prompt/validator).
- TMPV.NS annual net income (INR 823.9B) vs operating income (INR -283.6B) look inconsistent: Yahoo's demerger-period fundamentals, shown as the source reports them. Needs a data-quality note in the UI (M3/M4).

Verification gaps still open: no keyboard/a11y testing, no responsive testing, FMP not tested (key invalid), Gemini narrative only seen succeeding once (TMPV.NS run before this session's last changes).

---

## 14. Status update after Yahoo-only switch + M2 (2026-12-11)

| Item | Status | Evidence |
|---|---|---|
| FMP removed | **DONE** | no `fmp`/`FMP` string left in code; key no longer validated; `.env.example` recreated (it had gone missing from the repo — my earlier claim that it was present was wrong) |
| TLS verification disabled globally | **FIXED** | override removed; all three upstreams work with verification on |
| B7 fake SSE (quotes) | **FIXED for quotes**; research progress stream still fake (M5) | 2-min live SSE run |
| B8 500 on invalid ticker | **FIXED** | `GET /api/company/profile/ZZZZQQ` -> 404 `{code:"SYMBOL_NOT_FOUND"}` |
| B8 search junk rows / futures | **FIXED** | Apple, Tata Motors, NVIDIA, TCS, Reliance searches shown in the run; futures, crypto, blank rows gone; NVDA.TO collapsed |
| B9 no retry/backoff (Yahoo) | **FIXED**; Gemini retry/fallback chain still OPEN (M4) | 8 fault-injection tests |
| B10 peers (AAPL.TO / none for India) | **PARTIAL** | AAPL -> MSFT, GOOG, AMZN, META, TSLA; TMPV.NS/RELIANCE.NS now return India symbols, but they are Yahoo "also viewed" lists (TMPV.NS -> SBIN, INFY, ITC...), not true industry peers |
| Clearbit/FMP logo 404s | **FIXED** | 0 broken images, 0 failed requests (Playwright) |
| Landing AI Insights LLM call per page load | **FIXED (removed)** | component deleted |
| B1 caching | **FIXED** at section level (market data); reports still one blob (M5) | 6 cache tests |

New findings:
- **`backend/.env` DATABASE_URL is the placeholder `postgresql://USER:PASSWORD@localhost:5432/veracity`** (looks like the file was rebuilt from `.env.example`). Postgres is up on 5432 but auth fails. The market layer no longer needs the DB (snapshot store fails soft), but report snapshots/watchlist are down until the real URL is restored. I did not touch `.env`.
- `FMP_API_KEY` is still in your `.env` (unused; safe to delete).
- `gemini-2.5-flash-lite` returns 404 "no longer available to new users"; `gemini-3.5-flash-lite` works (3/3). `gemini-2.5-flash` 3/3 OK in the key check but the research narrative still hit 503 "high demand" on AAPL in later runs (transient).
- Yahoo's US-stock quotes are flagged "delayed 15 min" yet were 2–5 s old when measured; labels follow Yahoo's flag (conservative).

---

## 15. Status update after gap work + M3 (2026-12-12)

| Item | Status | Evidence |
|---|---|---|
| Period EPS / EBITDA / India movers / India news / peers (Yahoo gaps) | **Solved with labelled workarounds** | `Docs/history/GAP_WORKAROUNDS.md`; every derived value carries formula + inputs |
| ESG | **Confirmed impossible with Yahoo (0/10 tickers)** | ESG UI removed entirely |
| B10 peers quality | **FIXED** | same-industry hit rate NVDA 5/5, TMPV.NS 5/5, TCS.BO 4/4 (Yahoo "also viewed": 1/5, 0/5, 2/5) |
| B14 frontend lint | **FIXED** | 0 errors, whole frontend (old files replaced) |
| B16 split light/dark theme | **FIXED** | one token set, dark default, persisted light toggle (both verified in browser) |
| Fabricated UI data (static Nifty panel, sparklines, templated text) | **Gone** (UI rewritten) | no hard-coded market numbers in `frontend/src` |
| `.env.example` missing from repo | **FIXED** (recreated earlier) | `NEWS_GOOGLE_RSS` added |
| Accessibility | axe-core (WCAG 2 A/AA): 0 serious/critical on home, stock (dark and light) | `Docs/screenshots/verify-results.json`; minor/moderate findings not triaged; no screen-reader or keyboard-only manual test |
| Responsive | 360 px: no horizontal page overflow on home and stock page | found and fixed an absolutely-positioned chart overflow |

Real bugs the browser run caught during this work (all fixed): watchlist `this` binding (Watch button/`w` threw), invalid `<dl>` structure, light-theme contrast (accent/link colours), focusable elements inside `aria-hidden` sparklines, 360 px page overflow caused by chart elements escaping an `overflow-x` container.

Still open / unverified: Yahoo's US stocks are flagged "Delayed (15 min)" although quotes were seconds old (we follow Yahoo's flag); Indian quarterly cash-flow statements are empty at Yahoo (UI says so); constituent lists for Nifty/S&P are best-effort, not downloaded from the index providers; Google News RSS is a ToS grey area (switch `NEWS_GOOGLE_RSS`); research agent, evidence layer, verdict, report download, RAG chat: not started (M4+); Gemini 503s still unhandled for the (old) research endpoint; no frontend unit tests (vitest not set up yet).

---

## 16. Status update after Step 0 polish + M4 backend (2026-12-12)

| Item | Status | Evidence |
|---|---|---|
| Browser-local time vs exchange time | **FIXED** | header, chart tooltip/footer, news: "3:39 PM IST" / "3:01 PM ET"; verified with the browser set to Pacific/Auckland |
| "$" on index charts/stats | **FIXED** | ^GSPC, ^NSEI: no currency symbol, "points" |
| Negative earnings shown as "Data unavailable" | **FIXED** | "N/M (negative earnings)" with explanatory popover; sign-first money; footnote corrected |
| Indian number formatting | **FIXED** | ₹98,208 Cr, ₹3.33 L Cr, volumes in L/Cr (vitest + Playwright) |
| Home news ignored the US/India switch | **FIXED** | India = Google RSS (headline + link only) + Tavily, source chips |
| Financials table on 360 px | **FIXED** | pinned first column, scroll shadows; found a page-overflow bug (abs-positioned sr-only spans), fixed |
| Constituent lists were my own | **LOADER DONE; your CSVs pending** | until you drop the files the bundled best-effort lists are used, with a logged warning |
| `M&M.NS` rejected by the API (400) | **FIXED (found this session)** | symbol validation now allows `&` |
| Ungrounded AI narrative (old pipeline) | **REMOVED** | replaced by evidence -> validator-checked claims |
| Gemini 503 handling (was open since the audit) | **FIXED** | 3-tier chain, forced-failure runs logged in `Docs/history/m4-verification/` |

Honest limits of the M4 work:
- The scorecard thresholds are **my proposals** (general analysis conventions), **not back-tested**. Nothing verdict-related is visible in the UI.
- Verdicts on the four test tickers are mechanical outputs of those draft rules, e.g. AAPL scores BUY because margins, cash flow and momentum score high, while P/E 37.8 scores -1; that may be too generous for a stock at that multiple, which is exactly what sign-off should decide.
- The narrative validator checks numbers and words, **not meaning**: a claim can be numerically correct and still be a poor summary. It also cannot detect a wrong *interpretation* of a correct number.
- News tone is a keyword count (5% weight). Yahoo's ticker news is loosely related for some tickers.
- Groq's free tier (8k tokens/min) allows roughly one narrative per minute on the third tier.
- Peer P/E comparison is skipped for AAPL and RELIANCE.NS (peers matched at sector level only).
- No end-to-end test of the narrative with a real prompt-injection attempt against a live model (tested with a scripted model that obeys the injection, plus quoting/capping of the prompt).

---

## 17. Status update after the overnight run (2026-12-12)

| Item | Status | Evidence |
|---|---|---|
| Scorecard sign-off | **Applied (v1.0)** | owner decisions delegated and logged; `Docs/SCORECARD_RULES.md` regenerated |
| Research agent (M5) | **Built and verified** | SSE stages, Recommendation, drawer, report; 108 research checks + 281 regression checks |
| Ask AI (M6) | **Built and verified** | 20 browser checks, 80 retrieval checks, injection/hallucination/unknown-id tests |
| Compare | **Built and verified** | 29 browser checks |
| Terminal typography | **Done** | 3 self-hosted Plex families only; axe 0 violations in 96 runs |
| Test coverage target (>= 80% core) | **Met** | 87-100% per file, 97.7% aggregate |
| Backend lint | **0 errors** | 18 real issues fixed |
| Deployment prep | **Prepared, not deployed** | healthz, production checks, render.yaml, vercel.json, DEPLOY.md; production-mode local test passed |
| **Secrets in git history** | **OPEN, needs owner action** | two early commits contain real-looking Tavily/Groq key strings in `.env.example`; not pushed; see DEPLOY.md 0.4 |

New findings this run: `M&M.NS` was rejected by the API; the first "server is waking up" banner was stuck because `/healthz` lacked CORS headers; the narrative validator initially let date digits excuse a made-up percentage; real models invented numbers during testing and were caught. Still unverified: behaviour on real cloud hosts, Yahoo from a cloud IP, screen readers, browsers other than Edge.

