<h1 align="center">VERACITY</h1>

<p align="center"><em>Trust the evidence, not the hype</em></p>

<p align="center">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB">
  <a href="https://github.com/Udaykiran1111/Veracity/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/Udaykiran1111/Veracity/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>

[![VERACITY demo: home, search, stock page, evidence drawer, financials, research verdict, Ask AI, an Indian stock and Compare](Docs/media/veracity-teaser.gif)](https://drive.google.com/file/d/1LTy13X_o_1eDT4XBYxSvIR-2IME3yeSW/view?usp=sharing)

<p align="center"><a href="https://drive.google.com/file/d/1LTy13X_o_1eDT4XBYxSvIR-2IME3yeSW/view?usp=sharing"><strong>Watch the full demo</strong></a></p>

*The preview was recorded from a local run; waiting time is cut and the clip is slightly sped up.*

VERACITY is a stock market terminal on live Yahoo Finance data, with a research agent that shows the evidence for everything it says. It collects sourced facts about a US or Indian company, scores them with fixed published rules, and only then lets an AI model explain the result, checking every statement before you see it. It is decision support, **not financial advice**.

## Why it is different

- **Evidence first.** Figures carry their source and time; derived figures also show their formula and inputs. Click a number to see them.
- **Rule-based verdict.** BUY / HOLD / AVOID / INSUFFICIENT DATA comes from a [published scorecard](Docs/SCORECARD_RULES.md) computed from numbers only. The AI has no say in it.
- **The AI may only explain, and is validated.** Each statement must cite evidence and pass a check of its ids, numbers and wording. Statements that fail are removed.
- **No price predictions.** No price targets, forecasts, or buy or sell advice. Ask AI refuses "Should I buy this?".
- **Missing data is shown as unavailable.** It is never invented or filled with zero.

## Screenshots

| Home | Stock page |
|---|---|
| ![Home: index tiles, ticker, chart and market news](Docs/media/01-home.png) | ![AAPL: live price, one-year chart and key statistics](Docs/media/02-overview.png) |

| Research | Ask AI |
|---|---|
| ![Verdict, confidence, category scores and cited narrative](Docs/media/03-research.png) | ![An answer with its evidence citation](Docs/media/04-ask.png) |

## Architecture

The research flow, from a stock page to a checked answer:

```mermaid
flowchart LR
  UI["React terminal UI"]
  subgraph API["FastAPI backend"]
    Market["Market data<br/>quotes over SSE, charts,<br/>statements, news, peers"]
    Ev["Evidence builder<br/>source, time, formula"]
    SC["Rule scorecard<br/>deterministic"]
    LLM["LLM chain<br/>Gemini, then Groq"]
    Val["Validator<br/>ids, numbers, wording"]
  end
  Y[("Yahoo Finance<br/>unofficial")]
  N[("Google News RSS<br/>Tavily")]
  UI <--> Market
  Market --> Y
  Market --> N
  UI -- "Run research" --> Ev
  Ev --> Market
  Ev --> SC --> UI
  Ev --> LLM --> Val --> UI
  UI -- "Ask AI" --> LLM
```

One Yahoo client handles the request budget, retries and circuit breaker. PostgreSQL is optional and only holds Ask AI embeddings; without it they stay in memory. More detail: [`Docs/ARCHITECTURE.md`](Docs/ARCHITECTURE.md).

## Features

**Terminal (no AI)**
- Index tiles and ticker tape, market status and exchange clocks
- Search by name or ticker, including `.NS` and `.BO` listings
- Live quotes over SSE, labelled Live, Delayed or Closed
- Line and candle charts with eight ranges
- Key statistics and annual or quarterly financial statements
- News, peers, and US and India movers
- Watchlist stored in the browser only
- Compare companies side by side
- Rupee amounts in Cr and L Cr
- Dark and light themes, keyboard shortcuts

**Research agent (on demand)**
- Live checklist while it collects data
- About 83 sourced evidence items
- 20 rules over valuation, profitability, growth, cash flow, leverage, liquidity, price trend and news, with a confidence figure (data completeness × rule agreement)
- AI summary with evidence chips
- Ask AI over the collected evidence and headlines
- Report export as Markdown or print-ready HTML

**The verdict in brief:** weighted category scores give a number from −1 to +1. BUY is +0.35 or higher, AVOID is −0.25 or lower, otherwise HOLD; too little data gives INSUFFICIENT DATA. Thresholds live in `backend/app/data/rules.config.json`.

## Tech stack

| Layer | Used |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS, TanStack Query, Recharts |
| Backend | Python 3.13, FastAPI, Uvicorn, httpx, server-sent events |
| Market data | Yahoo Finance (unofficial, via `yfinance`), Google News RSS, Tavily (optional) |
| AI | Gemini with Groq fallback (optional), BM25 and embedding retrieval |
| Storage | In memory; PostgreSQL optional for embeddings |
| Quality | pytest, Ruff, Vitest, ESLint, Playwright, GitHub Actions |

## Quick start

Requirements: Python 3.12+ (developed on 3.13) and Node 22.12+.

### 1. Backend (first terminal)

Windows (PowerShell):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --port 5000
```

macOS / Linux:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app.main:app --port 5000
```

Check it at <http://localhost:5000/healthz>. Nothing needs configuring to start: every setting has a default. To add optional keys or change settings, create `backend/.env` (see the table below).

### 2. Frontend (second terminal)

Windows (PowerShell):

```powershell
cd frontend
npm ci
npm run dev
```

macOS / Linux:

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. The dev server proxies `/api` to the backend on port 5000, so the frontend needs no configuration locally.

The terminal works without any keys. Without an LLM key the research verdict still works, and the AI narrative and Ask AI answers show as unavailable. Put keys only in `backend/.env`, which git ignores.

### Environment variables

Create `backend/.env` with lines like `NAME=value` (the file is git-ignored), or set them in your shell or host. A variable in the real environment wins over `.env`. `ENV_FILE=path` loads a different file. Values below are placeholders, never real keys.

**Backend (`backend/.env`)**

| Name | Required? | What it does | Example placeholder |
|---|---|---|---|
| `GEMINI_API_KEY` | optional | Primary model for the AI summary and Ask AI, and for embeddings. Without it the AI parts show as unavailable. | `your-gemini-key` |
| `GROQ_API_KEY` | optional | Fallback model if Gemini fails. | `your-groq-key` |
| `TAVILY_API_KEY` | optional | Extra news search and article text. | `your-tavily-key` |
| `DATABASE_URL` | optional | PostgreSQL for Ask AI embeddings. Without it they stay in memory. | `postgresql://user:password@localhost:5432/veracity` |
| `PORT` | optional (5000) | Port to listen on. | `5000` |
| `HOST` | optional (`0.0.0.0`) | Address to bind. | `127.0.0.1` |
| `NODE_ENV` (or `APP_ENV`) | optional (`development`) | `production` refuses unsafe settings (wildcard CORS, disabled TLS checks). | `production` |
| `CORS_ORIGINS` | optional (`http://localhost:5173`); set it in production | Allowed frontend origins, comma-separated. | `https://your-frontend.example.com` |
| `NEWS_GOOGLE_RSS` | optional (`true`) | Use Google News RSS for headlines. | `true` |
| `SCORECARD_DRAFT_API` | optional (`true`) | `false` hides the scorecard from the API. | `true` |
| `FEATURE_AUTH`, `FEATURE_WATCHLIST_API` | optional (`false`) | Reserved switches; leave off. | `false` |
| `UNIVERSE_DIR` | optional (`backend/config/universe`) | Folder with index constituent CSVs. | `./config/universe` |
| `YAHOO_RPS` | optional (8) | Yahoo requests per second; lower it on shared cloud IPs. | `4` |
| `CACHE_TTL_MULTIPLIER` | optional (1) | Multiplies cache lifetimes; 3 suits cloud IPs. | `3` |
| `QUOTE_POLL_MULTIPLIER` | optional (1) | Slows live-quote polling. | `2` |
| `LLM_PRIMARY_MODEL`, `LLM_FALLBACK_MODEL`, `LLM_GROQ_MODEL` | optional | Model names for the three tiers of the chain. | `gemini-2.5-flash` |
| `LLM_TIMEOUT_MS`, `LLM_ATTEMPTS` | optional (30000, 3) | Per-call timeout and retries. | `30000` |
| `GEMINI_BASE_URL`, `GROQ_BASE_URL` | optional | Override the provider endpoints. | `https://api.groq.com/openai/v1` |
| `LLM_DEBUG_FAIL` | optional, testing only | `primary` or `all` forces model failures; ignored in production. | `primary` |
| `ENV_FILE` | optional | Path of a different env file to load. | `./my.env` |

**Frontend (`frontend/.env`, optional)**

| Name | Required? | What it does | Example placeholder |
|---|---|---|---|
| `VITE_API_URL` | optional locally; required for a hosted build | Backend origin, no trailing slash and no `/api`. Empty means use the dev proxy to port 5000. | `https://your-backend.example.com` |
| `VITE_FEATURE_AUTH`, `VITE_FEATURE_WATCHLIST_API` | optional (`false`) | Reserved switches; leave off. | `false` |

## Tests

Last run on 2026-12-16:

| Suite | Result |
|---|---|
| Backend `pytest` (mocks, no network or keys) | 249 passed |
| Frontend `vitest` | 44 passed |
| `ruff` and ESLint | clean |

CI runs these on every push and pull request. The browser regression (`frontend/e2e/final.mjs`) and the contract tests need running servers and live data, so CI skips them; the browser regression last passed 281 of 281 on 2026-12-12.

```bash
# from backend/ (on Windows use .venv\Scripts\python)
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
# from frontend/
npm test
npm run lint
# from contract/, with the backend running
BASE_URL=http://localhost:5000 ../backend/.venv/bin/python -m pytest . -q
# from frontend/, with both running (uses Microsoft Edge)
node e2e/final.mjs
```

To record the demo again (both servers running, ffmpeg installed; uses two LLM requests):

```bash
cd frontend
npx playwright-core install ffmpeg     # once
node e2e/demo.mjs                      # DRY=1 rehearses without video or LLM calls
node e2e/demo-convert.mjs              # GIF and MP4 into Docs/media (the MP4 is not committed)
```

## Project structure

```
backend/     FastAPI app (app/), tests, scorecard config, fonts for reports
frontend/    React terminal UI (src/) and browser scripts (e2e/)
contract/    API checks against a running backend, with recorded responses
Docs/        documentation (start at Docs/README.md)
render.yaml  backend deployment blueprint (untested)
```

## Status and limitations

- **The backend is not hosted 24/7**, because Yahoo blocks many cloud IPs. Run it locally. [`Docs/DEPLOY.md`](Docs/DEPLOY.md) is prepared but unverified.
- **Scorecard rules are not back-tested.** Thresholds are generic, with no sector-specific rules, so a verdict is not evidence of future returns.
- **The data source is unofficial.** Yahoo data may be delayed, change shape or be rate-limited.
- **No sign-in.** Anyone who can reach the server can spend your LLM quota.
- **Search can come back empty** for some names; searching the ticker works around it.
- **The validator checks numbers and wording, not meaning.**
- **Gaps:** no ESG, no reliable period EPS, no Indian quarterly cash flow; news tone is a keyword count; India movers and peers use bundled approximate index lists; research results are kept in memory only.

More: [`Docs/FINAL_STATUS.md`](Docs/FINAL_STATUS.md) and the [documentation index](Docs/README.md).

## Not financial advice

VERACITY is a research and learning tool. It does not recommend that you buy, sell or hold any security, and it makes no price predictions. The BUY / HOLD / AVOID label is the mechanical output of fixed rules on historical, third-party data that may be wrong or out of date. Check primary sources and consult a qualified adviser before making any decision.

## License

[MIT](LICENSE). The bundled IBM Plex fonts are under the SIL Open Font License. To report a security problem see [SECURITY.md](SECURITY.md).
