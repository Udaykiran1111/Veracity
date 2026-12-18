# VERACITY — Plan v2 (supersedes PHASE2_PLAN.md)

Direction: Google Finance-style terminal on live Yahoo data (Layer 1, no AI) + on-demand evidence-based Research Agent (Layer 2). See `ARCHITECTURE.md` and `DESIGN_SPEC.md`. Rules for every task: never fabricate; null = "Data unavailable"; never print key values; never cache failures; no price predictions; one commit per task; verify by running it.
Effort: S ≤ ½ day, M ≈ 1 day, L ≈ 2–3 days. Status: ☐ todo · ☑ done (updated as work proceeds).

Approved dev deps: ajv, vitest, @testing-library/react, playwright-core, axe-core. **Any runtime dependency requires asking first.**

## M0 — Foundations — **DONE except T0.4** (ends: clean local git repo, `npm test` works, excluded features hidden)
| ID | Task | Acceptance | Verify |
|---|---|---|---|
| ☑ T0.1 | `.gitignore` → secret scan → `git init` → initial commit | `.env*` (except `.env.example`), node_modules, dist, logs, scratch ignored; `git ls-files` has no secrets; scan = 0 hits | show `git ls-files` + scan output |
| ☑ T0.2 | `.env.example` + validated config module | Missing required var → readable fail; no `process.env` outside `config/`; keys never logged | run with var removed/present |
| ☑ T0.3 | Flags: sign-in + backend watchlist OFF | `/api/watchlist` 404 when off; UI hides sign-in/avatar/watchlist panel; default off; code retained | Playwright default vs flag on |
| T0.4 (redefined: Yahoo-only) | Key health check (Gemini, Tavily) + `scripts/probe-coverage.js` over every planned Yahoo endpoint for AAPL, MSFT, NVDA, TMPV.NS, RELIANCE.NS, TCS.BO, ^GSPC, ^IXIC, ^DJI, ^NSEI, ^BSESN → `DATA_COVERAGE.md` (fields, nulls, delay, latency, what Yahoo cannot give) | run + commit output |
| ☑ T0.5 | Test harness + repo cleanup | `npm test` (node:test) passes; stray scripts/logs/json moved or removed; README stub | `npm test` |

## M1 — Trust purge — **DONE** (ends: no fabricated value; real intraday)
| ID | Task | Acceptance | Verify |
|---|---|---|---|
| ☑ T1.1 | Delete hardcoded scoring | constants + `investmentScore` removed from API/UI | grep + response |
| ☑ T1.2 | Delete fabricated agents (bull/bear targets, SWOT, checklist, exec summary, defaults, ESG) | no template text; ESG says unavailable | run AAPL, TMPV.NS |
| ☑ T1.3 | Null-not-zero mapping, fix Yahoo fields (revenue, EPS, ownership…) | field-by-field AAPL/MSFT/TMPV.NS/RELIANCE.NS: real numbers or null | printed table + fixture unit tests |
| ☑ T1.4 | Remove fake news fallback | failure → `{status:"unavailable"}` | bad-key run |
| ☑ T1.5 | Real intraday chart with volume; remove `Math.random` and hardcoded sparklines | `/api/company/chart/:sym?range=` OHLCV; UI uses it | API output + Playwright |
| ☑ T1.6 | Remove canned chat fallback | LLM failure → 503 `analysis_unavailable` | forced failure |

## M2 — Market data layer (ends: live quotes streaming in a test page; charts, indices, movers via API)
| ID | Task | Acceptance | Verify | Eff |
|---|---|---|---|---|
| T2.1 | Provider interface + Yahoo provider (`providers/yahoo/*`, FMP removed) + registry; result envelope `{data,status,provider,fetchedAt,asOf}` | contract tests with fake provider; Yahoo split into modules | unit tests + live calls | L |
| T2.2 | Resilience: timeouts, backoff+jitter, circuit breaker, TLS verification **on** (no `NODE_TLS_REJECT_UNAUTHORIZED=0`) | simulated 429/5xx recover; all live calls pass with TLS on | fault-injection tests + live | M |
| T2.3 | Quote Hub: one shared poll/symbol, batched calls, interval by market state, caps, grace unsubscribe | 3 clients, 1 symbol → 1 upstream call per tick (counter) | metrics counter + test | L |
| T2.4 | SSE `/api/quotes/stream` + REST snapshot fallback; heartbeat; abort cleanup | events observed; client close stops poll | `curl -N`, Playwright | M |
| T2.5 | Freshness model: Live/Delayed/Closed/Stale with `quoteTime`, `fetchedAt` | labels correct for AAPL (US) vs TMPV.NS (never "Live") | recorded cases | S |
| T2.6 | Charts API: ranges 1D–Max, auto-interval, OHLCV, timezone/currency in payload | AAPL/TMPV.NS all ranges return monotone timestamps | script + tests | M |
| T2.7 | Indices, movers (gainers/losers/active, US + India), market status | real lists or `unavailable` (no hardcoded fallback lists) | API output; kill Yahoo → unavailable | M |
| T2.8 | Cache layer (bounded LRU, TTL table in ARCHITECTURE §5, failures never cached) | fake-clock TTL tests | tests | M |
| T2.9 | Validation, status codes (404 symbol not found), CORS allow-list, rate limit, helmet-style headers | tests per code | curl | M |
| T2.10 | Stats/statements/about/news/peers endpoints (Layer-1 data, evidence-tagged) | nulls explicit | API output for 4 tickers | L |

## M3 — Google Finance-style UI (ends: usable home + stock page, dark/light)
| ID | Task | Acceptance | Verify | Eff |
|---|---|---|---|---|
| T3.1 | Tokens, theme (dark default + toggle), app shell, disclaimer bar | per DESIGN_SPEC §4; contrast ≥ 4.5 | screenshots both themes | M |
| T3.2 | Global search (/, equities first, exchange+currency, dedupe, clean) | no futures/blank rows; Tata disambiguation | Playwright | M |
| T3.3 | Home: indices strip, market chart, movers tabs, market news, status, region switch | real data or unavailable states | Playwright | L |
| T3.4 | Stock quote header + FreshnessBadge via SSE hook | price ticks; badge honest | Playwright w/ delayed (.NS) + US | M |
| T3.5 | Price chart: ranges, line/candle, volume, crosshair | points match API | Playwright | M |
| T3.6 | Key stats grid + `<Metric>` null handling | no zeros for missing | 4 tickers | S |
| T3.7 | Financials tables Q/A × 3 statements | numbers match API | spot-check vs Yahoo | M |
| T3.8 | About, News, Similar companies (de-duped peers; Indian peers) | AAPL excludes AAPL.TO | Playwright | M |
| T3.9 | localStorage watchlist (no auth, no DB) | persists reload; flags unaffected | Playwright | S |
| T3.10 | States/a11y/responsive/shortcuts; lint clean for touched files; bundle split | axe 0 serious; 360 px works | axe + screenshots | M |

## M4 — Evidence layer + verdict + LLM chain (ends: sourced rule-based verdict via API)
| ID | Task | Acceptance | Verify |
|---|---|---|---|
| T4.1 | Evidence model + builders from provider output (ids, source, asOf, fetchedAt) | ≥ 30 items for AAPL; null → unavailable | unit + API |
| T4.2 | ~~FMP provider~~ **dropped** (Yahoo is the only source). Keep the provider interface/registry; evidence records `source: yahoo` | provider-interface test with a fake second provider | unit test |
| T4.3 | Rule scorecard (published thresholds, sign-off) → BUY/HOLD/AVOID/INSUFFICIENT | deterministic; all-null → INSUFFICIENT | table-driven tests |
| T4.4 | LLM chain Gemini → Flash-Lite → Groq (optional), retry/backoff, timeouts | forced 503 → fallback → all-fail "unavailable" | mock tests + live |
| T4.5 | Grounded narrative: ajv schema, claims→evidenceIds validator, no predictions, injection hardening | fake number / unknown id rejected | tests + adversarial fixture |

## M5 — Streaming research, Recommendation, evidence drawer, report (ends: full agent flow)
| ID | Task | Acceptance | Verify |
|---|---|---|---|
| T5.1 | Real SSE stages (each emitted when finished) via `Promise.allSettled` pipeline | event timestamps match work | `curl -N` |
| T5.2 | "Research this company" button + live step checklist | ✓/⚠ per stage | Playwright |
| T5.3 | Recommendation tab (verdict, confidence, Why→evidence, narrative, retry state) | LLM forced-fail shows retry, verdict stays | Playwright |
| T5.4 | Evidence drawer on every `<Metric>` and claim | matches API | Playwright |
| T5.5 | Report: Markdown + print-ready HTML (sources, timestamps, disclaimer); download buttons | all numbers exist in evidence (script check) | download + print preview |
| T5.6 | Research cache by evidence hash; failures never cached | tests | tests |

## M6 — RAG chat
| ID | Task | Acceptance | Verify |
|---|---|---|---|
| T6.1 | Keyword (BM25-style) retrieval over evidence + news; cited answers; "not in evidence" path | answers cite ids; empty retrieval → says so | tests + live |
| T6.2 | Ask AI tab with citation chips → drawer; injection-safe | adversarial question fails safely | Playwright |
| T6.3 | **(needs approval)** pgvector + embeddings for news/SEC filings; hybrid retrieval | recall test set | eval script |

## M7 — Hardening and final
| ID | Task | Acceptance |
|---|---|---|
| T7.1 | Tests: evidence, scoring, cache, LLM chain, API, mappers, injection; coverage ≥ 80% on core dirs |
| T7.2 | Lint = 0 errors |
| T7.3 | README (setup, env, diagram, sources, limitations) |
| T7.4 | Final E2E on AAPL, NVDA, TMPV.NS (+ RELIANCE.NS); `FINAL_STATUS.md` |
| T7.5 | (Later) PDF export |

## Mapping from old plan
Old M1 purge → new M1 (kept). Old M2 evidence/LLM → new M4. Old M3 reliability/security → folded into M2 (T2.2, T2.8, T2.9). Old M4 streaming/UI → new M5. Old M5 report/competitors/search → T5.5, T3.8, T3.2. Old M6 design → new M3. Old M7 → M7. New: Quote Hub/SSE, indices/movers, Google-Finance UI, localStorage watchlist, RAG.

## Open items
Gemini/Tavily keys (owner-managed). Groq key optional. FMP dropped. pgvector/embedding provider approval before T6.3. **Rule thresholds sign-off before T4.3 goes live (DRAFT now; see Docs/SCORECARD_RULES.md section 8 for the 7 decisions needed).**

## Progress log
- 2026-12-11: M0 (T0.1, T0.2, T0.3, T0.5) and M1 (T1.1–T1.6) done and committed; 17 backend tests pass. T0.4 waits for keys. Next: M2.
- Notes from M1 that change M2/M3/M4: Yahoo statements give no period EPS; `chart()` needs `period1` (not `range`); `meta.chartPreviousClose` is NOT yesterday's close; Clearbit logos are dead; Gemini 503s are frequent so the LLM fallback chain (T4.4) is important.
- 2026-12-11 (later): **Data-source change** — FMP dropped; Yahoo is the only market/financial source. `services/fmp.service.js` became `providers/yahoo/index.js`; FMP config/key removed. T0.4 redefined as a Yahoo coverage probe + key health check. M2 now includes Step-3 carry-over fixes (404 SYMBOL_NOT_FOUND, landing AI Insights caching, logo fallback, cross-listing dedupe).
- 2026-12-11 (M2 done, Yahoo-only):
  - **T2.1 PARTIAL**: `providers/yahoo/*` + `providers/index.js` registry + contract test (one file + one registry line to add a source). The `{data,status,provider,fetchedAt}` result envelope is NOT built yet (still plain returns / ProviderError).
  - **T2.2 DONE**: client wrapper (budget, timeout, retry/backoff+jitter, crumb reset, breaker, JSON timing logs) and **TLS verification ON** (verified working against Yahoo, Tavily, Gemini; `NODE_TLS_REJECT_UNAUTHORIZED=0` removed everywhere).
  - **T2.3/T2.4/T2.5 DONE**: Quote Hub + SSE + freshness labels. 2-minute live run: AAPL 12 updates (~10 s apart), TMPV.NS 1 (closed), second client added zero upstream calls (12 calls for 13 ticks).
  - **T2.7 DONE (US only)**: indices (US/India/global), movers (US), market news from Yahoo; India movers reported unavailable.
  - **T2.8 DONE**: bounded LRU, TTL table, in-flight dedupe, failures never cached.
  - **T2.9 DONE**: 404 SYMBOL_NOT_FOUND, validation, per-IP rate limits (chat 20/min, research 10/min, ...), CORS allow-list, security headers.
  - **T2.6** (charts) was delivered in M1; **T2.10** (stats/statements/about/peers endpoints in final shape) NOT done — legacy endpoints still serve the current UI.
  - Search cleanup done (equities/ETFs, no futures, cross-listing collapse, TMPV/TMCV hint). Carry-overs done: AI Insights removed, letter-avatar logos, peer dedupe.
  - 62 backend tests pass.
- 2026-12-12 (M3 done, plus gap work): 
  - DB fixed on the owner's side but `.env` DATABASE_URL had a stray trailing quote (`...schema=public"`); config now strips stray quotes (verified: connect, snapshot write/read, 3 real research snapshots saved, repeat request = `DB_HIT`).
  - **Step 0**: all six Yahoo gaps hard-checked with real calls on 8 tickers -> `Docs/history/GAP_WORKAROUNDS.md` (EPS: quarterly reported via earningsHistory + annual derived with guards; EBITDA: normalized/derived; ESG: 0/10, dead; India movers: Nifty 100 batch quote, matches Yahoo's own pages; India news: Google RSS + Tavily; peers: universe beats Yahoo "also viewed").
  - **T2.1 DONE** (envelope `{data,status,provider,fetchedAt,asOf}` on all new provider APIs; legacy methods kept). **T2.10 DONE** (`/api/stocks/:symbol/{stats,statements,about,news,peers,chart}`; legacy endpoints kept for old clients).
  - **M3 DONE** (T3.1-T3.10): UI rewritten (old fabricated-data UI deleted). Playwright 86/86 checks (AAPL, NVDA, TMPV.NS, RELIANCE.NS; both themes; all 8 chart ranges; candle mode; financials; watchlist; shortcuts; 360 px), axe-core 0 serious/critical, eslint 0 errors (whole frontend), 87 backend tests. Screenshots in `Docs/screenshots/`.
  - Not built (by design): research agent button is disabled "Coming soon"; M4 not started.
- 2026-12-12 (Step 0 polish + M4 backend, **scorecard DRAFT - awaiting sign-off**):
  - **Step 0 (7 items, 5 commits)**: exchange-time stamps with abbreviation (ET / IST) in the header, chart tooltip, chart footer and news times (verified with the browser set to Pacific/Auckland); index charts/stats in points (no currency symbol); P/E "N/M (negative earnings)" + sign-first money (-₹6.68, -$1.20) + corrected footnote; Indian grouping and one unit scheme (₹98,208 Cr, ₹3.72 L Cr, volumes in L/Cr); home news follows the US/India switch (India = Google RSS headline-only + Tavily, attributed, behind NEWS_GOOGLE_RSS); financials table on 360 px (pinned first column, scroll shadows, hint, no overflow bug); official constituent-list loader (`backend/config/universe/{nifty50,niftynext50,sp500}.csv`, falls back with a warning). Also fixed: `M&M.NS` (a Nifty 50 stock) was rejected by symbol validation. 67/67 new Playwright checks, 16 vitest tests, 8 financials screenshots.
  - **T4.4 DONE**: `src/llm/` chain gemini-2.5-flash -> gemini-3.5-flash-lite -> groq openai/gpt-oss-120b (`llama-3.3-70b-versatile` is not on this Groq account; models chosen from real probes). Retry x3 with exponential backoff + jitter on 503/429/timeout/empty; fatal codes skip the tier; never throws raw errors; all-fail -> `{status:"unavailable"}`; nothing cached. Verified live: forced 503 on the primary -> fallback model answered; both Gemini tiers forced down -> Groq answered. Real finding: Groq's free tier allows 8,000 tokens/min for this model, so `reasoning_effort=low` is set.
  - **T4.1 DONE**: `src/evidence/` 83 evidence items per company (AAPL, NVDA, TMPV.NS, RELIANCE.NS all >= 74 ok), section statuses, derived items carry formula + inputs, statuses `ok | unavailable | not_meaningful | not_applicable | not_comparable`.
  - **T4.3 DRAFT**: `src/scorecard/` (20 rules, thresholds in `rules.config.json`, deterministic); `Docs/SCORECARD_RULES.md` generated from the config. **Not in any UI; the HTTP API hides it unless `SCORECARD_DRAFT_API=true`.**
  - **T4.5 DONE**: `src/narrative/` ajv schema, evidence-id + number grounding, prediction/advice/injection rejection, untrusted-text quoting. Live: real model claims were rejected for an invented 70% and for a derived number.
  - **Old research pipeline REMOVED** (LangGraph graph/nodes, advisor, research/report/competitor/financial services, `/api/research`, `/api/chat`, `/api/report`, legacy company endpoints, @langchain deps). `snapshot.store` + Prisma model kept for T5.6.
  - 164 backend tests, 16 frontend unit tests.
  - **Next: owner sign-off of Docs/SCORECARD_RULES.md, then "continue" for M5.**
- 2026-12-12 (overnight run, all steps done; see Docs/history/OVERNIGHT_LOG.md and Docs/FINAL_STATUS.md):
  - Scorecard v1.0 approved by owner decisions (weights 25/20/15/15/10/5/5/5, "Price trend (descriptive)", High confidence needs completeness >= 0.80).
  - **Terminal typography/style** (Plex Mono/Sans/Condensed self-hosted, tape, status bar, function-key tabs): 153/153 checks, axe clean.
  - **M5 DONE** (T5.1-T5.5): real SSE research stages, Research tab with live checklist, Recommendation, evidence drawer, Markdown + A4 HTML report with number checker; forced-failure and all-tiers-failure verified through the UI.
  - **M6 DONE** (T6.1-T6.2; T6.3 done as Postgres arrays + Node cosine, not pgvector): Ask AI with BM25 + optional Gemini embeddings, refusals, grounding, injection tests, eval script.
  - **Compare** page. **M7**: coverage >= 87% on core dirs (97.7% aggregate), lint 0 errors both sides, 281/281 final regression, production-mode run, DEPLOY.md.
  - Open: owner must rotate/revoke keys found in git history before any push; official CSVs; deployment is untested on real hosts.

