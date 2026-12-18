# VERACITY — Architecture (v2 direction)

VERACITY is a Google Finance-style market terminal on live Yahoo Finance data, with an on-demand, evidence-based Research Agent on top.

Non-negotiable rules (apply to every layer): never fabricate; `null` means "Data unavailable"; never print or log key values; never cache failures; no price predictions; every number shown can be traced to a source and a timestamp.

## 1. Two layers, one data spine

```
                       ┌───────────────────────────────────────────────┐
                       │                  FRONTEND (React)             │
                       │  Layer 1: Terminal      Layer 2: Research     │
                       │  Home / Stock page      "Research this        │
                       │  (no AI)                 company" button      │
                       └───────┬───────────────────────┬───────────────┘
                   REST + SSE  │                       │ REST + SSE (stages)
                       ┌───────▼───────────────────────▼───────────────┐
                       │                BACKEND (FastAPI, Python)     │
                       │  Market API          Research API             │
                       │  /api/market/*       /api/research/*          │
                       │  /api/quotes/stream  /api/chat  /api/report/* │
                       └───────┬───────────────────────┬───────────────┘
                               │                       │
                       ┌───────▼───────┐       ┌───────▼───────────────┐
                       │ Quote Hub     │       │ Research Pipeline     │
                       │ (shared poll) │       │ collect → evidence →  │
                       └───────┬───────┘       │ rules → narrative     │
                               │               └───────┬───────────────┘
                       ┌───────▼───────────────────────▼───────────────┐
                       │      PROVIDER LAYER  (single source of truth) │
                       │  Yahoo Finance (only market source) · Tavily  │
                       └───────┬───────────────────────────────────────┘
                               │ every value normalised to Evidence
                       ┌───────▼───────────────────────────────────────┐
                       │  Evidence Store + Cache (memory LRU, Postgres)│
                       └───────────────────────────────────────────────┘
```

Layer 1 (Terminal) is deterministic: it renders provider data directly. No LLM is on its path, so it keeps working when every LLM is down.
Layer 2 (Research Agent) runs only when the user presses "Research this company". It reads the **same provider layer and the same evidence store**, so a number on the stock page and the same number in the report are the same evidence item (same source, same timestamp, or visibly a newer fetch).

## 2. Provider layer

One interface; adding a source = one file + one registry line.

```
DataProvider {
  name, capabilities: { search, quote, history, intraday, statements, ratios, ownership, peers, news, movers, indices }
  search(q) quote(sym[]) history(sym, range, interval) statements(sym, period)
  ratios(sym) ownership(sym) peers(sym) news(sym|market) movers(kind) indices()
}
every method → { data|null, status: "ok"|"partial"|"unavailable", provider, fetchedAt, asOf, reason? }
```

| Provider | Role | Notes |
|---|---|---|
| Yahoo (public endpoints via `yfinance`'s session layer, unofficial) | **The only market/financial data source**: quotes, charts, statements, movers, indices, search, news, India (.NS/.BO) | No key. Unofficial: may throttle or change shape. Some exchanges delayed 15–20 min (NSE/BSE and most non-US are not real-time). Measured coverage: `Docs/DATA_COVERAGE.md`. |
| Tavily | Company and market news (optional; see DATA_COVERAGE.md recommendation) | Needs key. Failure → `status: "unavailable"`, never substitute text. |

FMP was evaluated and dropped (free tier too limited). The provider interface stays so another source can be added later with one file plus a registry line, but no second provider is built now.

Resolution: with a single provider every evidence item records `source: yahoo`; if a second provider is ever registered, the per-field fallback walk (first `ok` wins, failures recorded) applies. Retries: bounded exponential backoff with jitter on 429/5xx/timeouts; every call has a timeout; circuit-breaker per provider (open for 30 s after 5 consecutive failures).

## 3. Evidence model

```
Evidence {
  id            "AAPL:fin:revenue:FY2025"   // stable, human-readable
  symbol, category  // profile | price | fundamentals | ratio | ownership | news | peer | macro
  label, value (number|string|null), unit, currency
  period?, asOf, fetchedAt
  source        // provider name (+ sourceUrl when available)
  status        // ok | unavailable
  via?          // fallback chain note
}
```

- Null stays null; `status:"unavailable"` with a `reason`. Nothing is defaulted to 0.
- Derived values (growth %, margins) are separate evidence with `derivedFrom: [ids]` and a stated formula.
- The UI `<Metric>` renders value + unit; "—" and "Data unavailable" for null; click opens the **evidence drawer** (value, source, fetchedAt, asOf, fallback used).
- Research output references evidence by id only. A validator rejects narrative claims whose ids don't exist or whose numbers don't match.

## 4. Live quote design

Goal: many browsers can watch many symbols without multiplying calls to Yahoo.

```
 Browser A ─┐  GET /api/quotes/stream?symbols=AAPL,MSFT        ┌── Yahoo quote(batch)
 Browser B ─┼─▶ SSE endpoint ─▶ Quote Hub ──(one poll/symbol)──┤   every N seconds
 Browser C ─┘      ▲  subscribe(sym) / unsubscribe on close     └── (batched: one call
                   │                                                for all active symbols)
                   └──── fan-out: {symbol, price, change, pct, volume, marketState,
                                   quoteTime, fetchedAt, realtime: bool}
```

- **One shared poll per symbol** regardless of viewer count; symbols with no subscribers stop being polled after a 30 s grace. All active symbols are fetched in one batched Yahoo call per tick.
- **Interval by market state** (from Yahoo `marketState`): REGULAR 5 s (US) / 10 s (others); PRE/POST 30 s; CLOSED 5 min (last-close only, no stream churn). Hard caps: max symbols per client (25), max total polled symbols (200), global request budget with back-off when Yahoo errors.
- **Labels (honesty), as implemented (`backend/app/freshness.py`):** every quote carries `quoteTime` (exchange timestamp), `fetchedAt`, `ageSec` and Yahoo's own `exchangeDataDelayedBy`. `Live` only when the market is open AND Yahoo reports delay 0 (today: US indices); open + delay > 0 (or unknown) is `Delayed (N min)`; closed/after-close is `Closed`. Measured reality (see DATA_COVERAGE.md): US stocks are flagged 15 min delayed by Yahoo but quote timestamps were only 2–5 s old, so we follow Yahoo's flag and show the real `quoteTime` too. The UI always shows the label and "Updated hh:mm:ss". We never claim real-time for NSE/BSE.
- If the poll fails: the last good quote stays with a "stale" badge and age; after 2 minutes the price is greyed and marked "Data unavailable".
- SSE: heartbeat comment every 15 s, `retry:` hint, per-client abort cleanup; frontend falls back to polling `GET /api/market/quotes` if SSE drops.
- **Disclosure:** Yahoo Finance data comes from an unofficial endpoint. It may break, be rate-limited, or return delayed values; it is not suitable for trading decisions.

## 5. Cache TTL plan

| Data | TTL | Notes |
|---|---|---|
| Live quote (Quote Hub) | 1 poll interval | in-memory only |
| Intraday chart (1D/5D) | 60 s | |
| Daily history (1M–Max) | 15 min open / 6 h closed | |
| Indices, movers | 60 s | |
| News (company/market) | 10 min | |
| Profile | 24 h | |
| Statements, ratios, ownership | 24 h (statements 7 d after latest filing is stable) | |
| Peers | 24 h | |
| Research narrative | keyed by hash of evidence set; reused only if hash unchanged | |
| **Failures** | **never cached** (optional 15 s negative TTL for provider errors, not for AI) | |

Memory LRU (bounded) in front; Postgres stores report snapshots (for history and the report endpoint) but a snapshot with an unavailable section is never served as complete.

## 6a. As built in M4 (backend only; no UI yet)

```
services/evidence_service.py  --gather(return_exceptions)--> stats, about, fundamentals, statements x3, 1Y chart, peers, news
        |  (peers capped at 10 s; any source failing = its evidence items become "unavailable")
        v
evidence/build.py (pure)  ->  83 Evidence items + section statuses + caveats
        |                         ids: profile.* quote.* valuation.* profitability.* growth.* leverage.* liquidity.*
        |                              cashflow.* dividends.* ownership.* momentum.* peers.* news.*
        +--> scorecard/scorecard.py (pure, data/rules.config.json, v1.0)  -> verdict + confidence + rule table
        +--> narrative/ prompt -> llm/chain (gemini -> gemini lite -> groq) -> validate (JSON schema + ids + numbers + language) -> claims[]
```
- Evidence statuses: `ok`, `unavailable`, `not_meaningful` (e.g. P/E with negative EPS), `not_applicable` (e.g. EBITDA for banks), `not_comparable` (discontinued operations, structural breaks, currency mismatch).
- The verdict is computed from numbers only and never reads text. The narrative never sees the verdict.
- API: `GET /api/stocks/:sym/evidence`; `GET /api/stocks/:sym/analysis[?narrative=1]` (scorecard only when `SCORECARD_DRAFT_API=true`).
- Removed in M4: the LangGraph research pipeline, `/api/research`, `/api/chat`, `/api/report` (to be rebuilt on this evidence layer in M5/M6).

## 6. Research Agent pipeline (Layer 2)

```
POST/GET research ─▶ stage events (SSE) as each REALLY finishes:
 validate ▶ profile ▶ prices ▶ financials ▶ ratios/ownership ▶ news ▶ peers
        ▶ evidence assembled ▶ rule scorecard ▶ narrative (LLM) ▶ validate ▶ done
```

- Stages run via `Promise.allSettled` where independent; each emits `{stage, status, durationMs, evidenceCount}`.
- **Rule-based verdict** (deterministic, published thresholds, sector/currency agnostic ratios): BUY / HOLD / AVOID / INSUFFICIENT DATA; confidence = data completeness × rule agreement. No price targets.
- **LLM only writes narrative**, receives evidence items and must emit `claims[{text, evidenceIds[]}]`; JSON-schema (ajv) validated; ids/numbers verified; failure → "Analysis unavailable — retry" (verdict still shown).
- LLM chain: Gemini 2.5 Flash → Gemini 2.5 Flash-Lite → Groq (optional) with retry/backoff; never cached on failure.
- Prompt-injection: news/user text is delimited untrusted data, control-stripped, length-capped; schema rejects free-form instructions.

## 7. RAG plan (Ask AI)

Phase 1 (M6a): **keyword retrieval over the evidence store** — BM25-style scoring over evidence labels + values + news snippets for the current symbol; top-k (≤ 20) items go into the prompt with their ids; answers must cite ids; "not in the collected evidence" is the expected answer when retrieval is empty.
Phase 2 (M6b, needs approval for Postgres `pgvector` extension and an embedding model/provider): chunk + embed news articles and SEC filings (EDGAR 10-K/10-Q for US; no equivalent free structured source for India), hybrid retrieval (keyword + vector), citations by chunk id + URL + date. Embeddings via a free provider chosen after owner approval. Retrieval never crosses symbols.

## 8. Request/response flows

```
Home:   GET /api/market/indices ─▶ Hub/cache ─▶ Yahoo ─▶ [cards]
        GET /api/market/movers?kind=gainers|losers|active
        GET /api/market/news ─▶ Tavily (+Yahoo news fallback)
Stock:  GET /api/stocks/:sym/quote      (snapshot) + SSE /api/quotes/stream
        GET /api/stocks/:sym/chart?range=1D..MAX&interval=auto  (OHLCV)
        GET /api/stocks/:sym/stats | statements?period=q|a | about | news | peers
Agent:  GET /api/research/stream/:sym   (SSE stages + result)
        GET /api/report/:sym?format=md|html
        POST /api/chat {symbol, question} ─▶ retrieve(evidence) ─▶ LLM ─▶ cited answer
```

## 9. Feature flags
`FEATURE_AUTH` (off), `FEATURE_WATCHLIST_API` (off; DB-backed legacy), `VITE_FEATURE_AUTH` (off). The v1 watchlist is **browser localStorage only** (no auth, no DB), planned in M3.

## 10. Known limits (stated up front)
Yahoo is unofficial; non-US quotes are delayed; ESG, insider detail and some Indian fundamentals may be unavailable; intraday history limited by Yahoo's window (1D ≈ 1–5 min bars, 5D ≈ 5–15 min). FMP/India coverage is unmeasured until the T0.4 probe runs.

## 7. Backend implementation (current)

The backend is **Python 3.13 / FastAPI** (`backend/app/`). It was first written in Node (Express); and the port is documented in `Docs/history/PY_PORT_LOG.md`. Module map (folder -> job): `main.py` builds the app; `config.py` reads the environment; `security.py` (headers, CORS, rate limits, symbol validation); `routes/api.py` (every endpoint, SSE streams); `providers/yahoo/` (the only Yahoo code: client with budget, retries, breaker; mappers; chart planner; provider); `services/` (quote hub, news chain, peers/universe, market, evidence, research, caching wiring); `evidence/`, `scorecard/`, `narrative/`, `llm/`, `retrieval/`, `rag/`, `report/` (the pure logic); `data/rules.config.json` (all thresholds); `assets/fonts` (embedded in the report). Concurrency is `asyncio`; blocking Yahoo calls run in worker threads. Postgres is optional and only holds the Ask AI embeddings table (`asyncpg`, created on demand); there is no ORM and no migration step.
