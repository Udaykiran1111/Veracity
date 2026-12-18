# VERACITY explained in plain language

A guide for you, the author, to explain this project to teachers or interviewers. It assumes you know basic Python and only a little JavaScript: the backend is Python (FastAPI), and the short JavaScript appendix explains what the browser side does. Every file name below is real; open it while reading.

Numbers quoted here (tests, rules, weights) were true when this file was written. If you change the code, re-check them against `Docs/FINAL_STATUS.md`.

---

## 1. What VERACITY is, in one breath

VERACITY is a stock-market website with two layers.

- **Layer 1, the market screen.** Live prices, charts, financial statements, news and peers for US and Indian stocks. All of it comes from Yahoo Finance. There is no AI in this layer.
- **Layer 2, the research agent.** You press "Run research" on one company. The app gathers about 83 facts ("evidence items"), scores them with fixed rules, and produces a verdict: BUY, HOLD, AVOID or INSUFFICIENT DATA. An AI model then writes a short explanation, but only from those facts. Every number in the explanation can be clicked to see where it came from.

It is **decision support, not financial advice**, and it never predicts prices.

---

## 2. The 2-minute spoken version

> "VERACITY is a market website with a research assistant built on one rule: nothing is shown unless we can trace it to a source.
>
> The first layer is a market screen. It shows live prices, charts, financial statements, news and peer companies for US and Indian stocks. All data comes from Yahoo Finance, and the page says honestly whether a price is live, delayed or closed.
>
> The second layer is the research agent. When you press 'Run research' on a company, the backend collects about eighty facts, such as profit margin, debt ratio or revenue growth. We call these *evidence items*. Each one has a source and a timestamp. If a value is calculated rather than read directly, we store the formula and the inputs.
>
> Then a **rule-based scorecard** judges those facts. It has twenty rules in eight categories, with weights for valuation, profitability, growth and so on. The rules and thresholds are in a plain config file, so anyone can read them. The scorecard produces the verdict and a confidence level. The AI does **not** decide the verdict.
>
> Only after that does an AI model write a short explanation. It may only cite evidence items. A validator checks its answer and rejects anything with a number that is not in the cited evidence, advice language, or price predictions. If the model fails, the app tries a second model and then a third. If all fail, you still get the verdict and a message that the narrative is unavailable.
>
> Finally, an 'Ask AI' tab lets you question the collected evidence. It refuses advice questions and says 'not in the collected evidence' when it has nothing to go on.
>
> It is tested with about 250 automated backend tests, 118 contract checks against the running server, and a browser regression of 281 checks."

---

## 3. The 5-minute spoken version

Use the 2-minute version as the opening, then add these paragraphs.

> **The problem.** Many finance tools either show a bare number with no source, or let an AI chatbot say whatever sounds plausible. I wanted the opposite: a tool where you can always ask 'where did this come from?' and get a real answer.
>
> **Layer 1, data.** The backend is Python with FastAPI. It talks to Yahoo Finance through the same public endpoints that the `yfinance` library uses, with its cookie and crumb handling. I wrapped every call with a rate limiter, retries with backoff, a timeout and a circuit breaker, so a Yahoo outage or a 429 error does not crash the app. Every response has the same envelope: the data, a status, the provider, when it was fetched, and the market-data time. Live prices reach the browser over Server-Sent Events, a one-way stream from server to browser.
>
> **Missing data.** If Yahoo does not have a value, we show 'Data unavailable'. We never fill in a guess. If we calculate something, such as a P/E from price and earnings, the interface marks it 'derived' and shows the formula.
>
> **Layer 2, evidence.** The evidence builder turns raw Yahoo data into about eighty items. Each item has an id, a value, a unit, a status (ok, unavailable, not meaningful, not applicable, not comparable), a source and a time. News articles are stored too, as text for retrieval.
>
> **The scorecard.** Twenty rules, each looking at one or two evidence items. For example: 'net margin above 15% scores +1; below 5% scores −1'. Rules sit in eight categories with weights: valuation 25%, profitability 20%, growth 15%, cash flow 15%, leverage 10%, liquidity 5%, price trend 5% and news 5%. The weighted average gives a score. At +0.35 or more it is BUY, at −0.25 or less AVOID, otherwise HOLD. A separate confidence measure combines how much data we had with how much the rules agreed. If too much data is missing, the verdict is INSUFFICIENT DATA rather than a guess.
>
> **The AI step.** The model receives only the evidence and the scorecard, and must return JSON in a fixed shape. Our validator then checks it: are all cited ids real, are all numbers present in the cited evidence, is there advice or prediction wording, did it repeat instructions hidden in a news headline? If the check fails, the narrative is dropped, never shown. The chain of models is Gemini 2.5 Flash, then Gemini 3.5 Flash-Lite, then Groq's gpt-oss-120b.
>
> **Ask AI.** I built a small search engine over the collected evidence (BM25 keyword ranking, plus optional embeddings). Only the best matching pieces go to the model, and the answer must cite them.
>
> **Testing.** About 250 backend tests with mocks (pytest), 118 contract tests that call the running server and check shapes, units and the event order, 44 frontend tests, and a Playwright browser run of 281 checks including 96 accessibility scans. The core packages have 92-99% line coverage.
>
> **Limits.** Yahoo is an unofficial, free source. The rules are my judgement, not a validated trading model. The verdict describes the past data and is not a forecast. Deployment has been prepared but not tested on real hosting yet."

---

## 4. The flow as a diagram

### Research flow

```mermaid
flowchart LR
    Y[Yahoo Finance<br/>prices, statements, news] --> P[Provider<br/>limiter, retry, breaker]
    P --> E[Evidence items<br/>about 83, each with source,<br/>time and formula if derived]
    E --> S[Rule scorecard<br/>20 rules, 8 categories<br/>BUY / HOLD / AVOID]
    S --> N[Grounded AI narrative<br/>Gemini, then Gemini lite,<br/>then Groq]
    E --> N
    N --> V{Validator<br/>unknown ids? invented numbers?<br/>advice? prediction?}
    V -- passes --> U[UI: Recommendation,<br/>evidence drawer, report]
    V -- fails --> X[Narrative withheld<br/>verdict still shown]
    S --> U
    E --> U
```

### Ask AI flow

```mermaid
flowchart LR
    Q[Your question] --> G{Advice or<br/>prediction?}
    G -- yes --> R[Refuse politely<br/>no AI call]
    G -- no --> K[Search the evidence<br/>BM25 keywords<br/>plus optional embeddings]
    K --> H{Anything<br/>relevant found?}
    H -- no --> NF["That is not in the<br/>collected evidence"]
    H -- yes --> L[LLM chain answers<br/>using only those pieces]
    L --> C{Validator}
    C -- passes --> A[Answer with citations]
    C -- fails --> D[Answer withheld]
```

---

## 5. Code map

The project has two parts: `backend/` (the server) and `frontend/` (what runs in the browser). They talk over HTTP at `/api/...`.

### Backend (`backend/app/`, Python)

| Folder or file | What it does | Open first |
|---|---|---|
| `main.py` | Builds the FastAPI app (`create_app`): security layer, error handlers, `/healthz`, then registers the routes. `uvicorn app.main:app` starts it. | `main.py` |
| `config.py` | Reads environment variables (ports, keys, limits) in one place and checks them. In production it refuses to start with unsafe settings. | `config.py` |
| `security.py` | One middleware for security headers, CORS allow-list, rate limits and symbol validation. | `security.py` |
| `routes/api.py` | Every URL (`/api/stocks/{symbol}/stats`, the SSE streams, ...) and the function that answers it. Thin: it calls services. | `routes/api.py` |
| `services/` | The business logic: quote hub (shared live polling), news chain, peers and universe, market lists, evidence collection, the research orchestrator, and `wiring.py` that connects the parts. | `services/research.py`, `services/evidence_service.py` |
| `providers/yahoo/` | The only place that talks to Yahoo: `client.py` (budget, retries, breaker, session), `mappers.py` and `provider.py` (turn Yahoo's shapes into ours). | `client.py`, `provider.py` |
| `evidence/` | Turns data into about 83 evidence items with ids, statuses and formulas. | `evidence/build.py` |
| `scorecard/` + `data/rules.config.json` | The 20 rules and the verdict maths. All thresholds live in the JSON file. | `scorecard/scorecard.py` |
| `llm/` | Calls the AI models (plain HTTP). Tries the next model if one fails. Never raises raw provider errors. | `llm/chain.py` |
| `narrative/` | Builds the prompt, defines the answer shape (JSON schema) and **validates** the model's answer. | `narrative/validate.py` |
| `retrieval/`, `rag/` | Search over the evidence for Ask AI (BM25 + optional embeddings) and the Ask AI flow. | `retrieval/bm25.py`, `rag/ask.py` |
| `report/` | Turns a result into a Markdown / printable report and checks every number in it. | `report/render.py` |
| `cache.py`, `ttl.py`, `limiter.py`, `errors.py`, `logger.py` | Small shared tools: cache with expiry, how long each kind of data is kept, request budget, error envelope, JSON logs. | `cache.py` |
| `tests/` | The automated tests (`pytest`), with fakes instead of real Yahoo or AI calls. | `tests/test_evidence_scorecard.py` |

Outside `backend/app`: `contract/` holds tests that call any running backend (`BASE_URL=...`) and check status codes, JSON shapes, units, "null not zero", error envelopes, CORS headers and the research event order; `scripts/` holds `gen_scorecard_doc.py`, which regenerates `Docs/SCORECARD_RULES.md` from the rules file.

### Frontend (`frontend/src/`)

| Folder | What it does | Open first |
|---|---|---|
| `main.jsx`, `App.jsx` | `main.jsx` starts React. `App.jsx` lists the pages (home, stock, compare). | `App.jsx` |
| `pages/` | One file per screen. | `pages/Stock.jsx`, `pages/Home.jsx`, `pages/Compare.jsx` |
| `components/layout/` | The frame around every page: ticker tape, status bar, header, footer disclaimer. | `AppShell.jsx` |
| `components/stock/`, `market/`, `chart/` | Pieces of the stock and home pages: quote header, financials table, movers, chart. | `chart/PriceChart.jsx` |
| `components/research/`, `ask/`, `report/` | The research tab, verdict view, Ask AI chat and report. | `research/RecommendationPanel.jsx` |
| `components/evidence/` | The slide-in drawer that explains where a number came from. | `evidence/EvidenceDrawer.jsx` |
| `hooks/` | Reusable "behaviours": live quotes, research stream, theme, hotkeys. | `hooks/useResearch.js` |
| `lib/` | Plain helper functions: number and date formatting, comparing series. | `lib/format.js` |
| `e2e/` | Browser test scripts (Playwright) that click through the app and take screenshots. | `e2e/final.mjs` |

### How the project was built (the migration story)

The backend was first written in Node (Express). I then rewrote it in Python (FastAPI) and made the new server answer exactly like the old one, so the React app did not change. The proof that the two behave the same is in `Docs/history/PY_PORT_LOG.md`, `Docs/history/PY_DIFF_REPORT.md` and `Docs/history/PY_DATA_COVERAGE.md`: a contract suite (118 checks) that passed against both servers, a "same input, same output" test of the evidence builder, scorecard, prompt, validator and report, and a comparison of more than 2,300 live data fields for seven stocks where every difference is explained.

---

## 6. The Python ideas the code relies on

### 6.1 `async` / `await`: waiting for slow things

Fetching from Yahoo takes time. With `asyncio` a function marked `async def` can use `await` to pause *itself* until a result arrives, while the server keeps answering other people. From `services/research.py`:

```python
evidence = await self.evidence_service.collect(sym, on_stage=stage, signal=signal)
scorecard = evaluate(evidence)
```

Read it as: "wait until the evidence is collected, then score it." `evaluate` has no `await` because it only does arithmetic. To run several slow things at once we use `asyncio.gather(...)`: the evidence service fetches profile, prices, statements, news and peers in parallel and reports each group the moment it really finishes. Yahoo's library is blocking (it would freeze the server), so `providers/yahoo/client.py` runs each call in a worker thread with `asyncio.to_thread`.

### 6.2 FastAPI routes: a URL and a function

FastAPI receives web requests. A route is a function decorated with the URL it answers. From `routes/api.py`:

```python
@r.get("/api/stocks/{symbol}/stats")
async def stats(symbol: str):
    s = symbol_param(symbol)
    return await guarded(s, _env(S.cache.wrap(f"stats:{s}", S.ttl["stats"], lambda: S.provider.get_stats(s))))
```

- `{symbol}` is a placeholder, so `/AAPL/stats` and `/TMPV.NS/stats` both match; the value arrives as the argument `symbol`.
- `symbol_param` rejects junk such as `AAPL;DROP` with a clean 400 error.
- `guarded(...)` turns any exception into a proper JSON error instead of a crash.
- `S.cache.wrap(...)` means "use the remembered answer if fresh, otherwise call Yahoo".
- Whatever the function returns (a dictionary) becomes the JSON the browser receives.

### 6.3 Caching: do not repeat expensive work

A cache is a notebook of recent answers; each entry has a "valid until" time (TTL). In `cache.py`, `wrap(key, ttl_seconds, fn)` looks for `key`. A fresh entry is returned; otherwise `fn()` runs, the result is stored and returned. If ten people ask at once, only one call is made and they share the result ("single flight"). Failures and "unavailable" results are never stored, so one bad moment does not stick around.

### 6.4 SSE: the server talks, the browser listens

Server-Sent Events keep one HTTP connection open and let the server push messages. We use it for live prices and for the research progress checklist. In `routes/api.py`:

```python
def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ...)}\n\n"
```

The research endpoint is an *async generator*: a function that `yield`s one message each time a stage really finishes ("profile", "prices", "scorecard", ...) and, in its `finally:` block, cleans up when the browser disconnects (it also cancels the running work, so an abandoned research run stops spending AI quota). It is simpler than WebSockets because data only flows one way.

### 6.5 Dictionaries, `None` and "never zero"

Data travels as Python dictionaries that become JSON. Missing data is `None` (JSON `null`), never `0`: `0` would claim "the source says zero". Helpers such as `is_num()` and `g(obj, "a", "b")` (safe nested lookup) in `util.py` keep that rule in one place. A few helpers there exist only to reproduce the original Node output exactly (for example JavaScript's rounding of `-0.5`), which is why the port could be verified byte for byte.

### 6.6 Tests with pytest

A test is a function whose name starts with `test_`; `assert` checks a claim. Fakes replace Yahoo and the AI (see `tests/fixtures.py`), so tests are fast and never spend quota. `pytest -q` runs all of them; `--cov=app` adds coverage. The `contract/` tests are different: they call a *running* server over HTTP.

### 6.7 Environment variables

Secrets such as API keys are not in the code. They live in `backend/.env`, which is never committed to git. `config.py` reads them once at start-up and refuses unsafe production settings.

### Appendix: what the frontend JavaScript does

The browser side is React (`frontend/src`). You only need four ideas:

- A **component** is a function that returns what a piece of screen looks like. `VerdictBadge` takes a verdict and returns the coloured badge.
- **State** (`useState`) is a value a component remembers; when it changes React redraws that part. In `MarketNewsList.jsx`, `const [all, setAll] = useState(false)` remembers whether "Show more" was clicked.
- A **hook** is a reusable bundle of state and effects whose name starts with `use`. `hooks/useResearch.js` opens `new EventSource(url)` and ticks the checklist as the server's messages arrive; the Research panel only says "start" and reads the state.
- **React Query** (`useQuery`) fetches data from the API, caches it in the browser and handles loading and error states. Number formatting (`$4.92T`, `₹3.72 L Cr`) lives in `lib/format.js`.

The frontend has no business rules: it displays what the API sends.

---

## 7. Why we built it this way

**Evidence first.** The AI should never be the source of facts. So facts are collected first, each with a source and time, and everything else, the score and the text, is built on top and has to point back to them. That is what makes the "click a number to see where it came from" feature possible.

**Rules for the verdict, AI for the words.** An AI model can give different answers on different days and cannot show why. Fixed rules give the same verdict for the same data and every threshold is visible in `rules.config.json`. The AI is used only where it is good: turning the result into readable sentences.

**No price predictions.** No method here can honestly predict a price. A tool that pretended to would be misleading. The validator rejects prediction wording, and the scorecard describes the past data only. Even "momentum" is shown as "Price trend (descriptive)".

**A fallback chain of models.** Free AI tiers fail often with rate limits or outages. So we try Gemini 2.5 Flash, then Gemini 3.5 Flash-Lite, then Groq. If all fail, the user still gets the verdict, because the verdict never depended on the AI.

**Yahoo only.** One free source with both US and Indian coverage keeps the project simple and free to run. We tried to avoid the many accounts, keys and rate limits other APIs bring. The cost is dependence on an unofficial source, which is why the provider layer has retries, a breaker and honest "unavailable" states.

**The validator rejects invented numbers.** Language models sometimes produce a plausible number that is not in the data. During testing, real models did exactly that, and the validator caught it. It extracts every number from the narrative and requires each to be present in the cited evidence. If not, the narrative is withheld.

**Null means "Data unavailable".** Showing a dash with an honest label is better than a guess that looks real.

---

## 8. Likely viva / interview questions

**Basics**

1. **What is VERACITY in one sentence?** A market website with a research agent that produces a rule-based verdict from sourced evidence and explains it with AI that is only allowed to quote that evidence.

2. **What is the tech stack?** Backend: Python 3.13, FastAPI, uvicorn, httpx, `yfinance` (its Yahoo session layer), `jsonschema`, optional PostgreSQL through `asyncpg`. Frontend: React 19, Vite, Tailwind, Recharts, React Query. AI: Gemini and Groq over plain HTTP. Tests: pytest (backend), Vitest (frontend), Playwright and axe-core (browser).

3. **Where does the data come from?** Yahoo Finance only, through the public Yahoo endpoints using `yfinance`'s cookie/crumb session. News for India also uses Google News headlines and Tavily web search, each labelled with its source.

4. **Why two layers?** The market screen is useful without AI and always works. The research agent is on demand. If the AI fails, Layer 1 and the verdict still work.

5. **What is an "evidence item"?** One fact with an id, value, unit, status, source and time. If it is calculated, it also stores the formula and inputs.

6. **What does "derived" mean?** A value we calculated instead of reading directly, for example P/E from price and earnings per share. The UI marks it and the drawer shows the formula.

**How the verdict works**

7. **How is the verdict computed?** Twenty rules each give +1, 0 or −1 from an evidence value. Rules are grouped into eight categories with weights. The weighted average is the score: ≥ +0.35 BUY, ≤ −0.25 AVOID, otherwise HOLD. There are also vetoes: for example BUY is blocked when profitability, cash flow or leverage scores very badly.

8. **Who chose the thresholds?** I did, as a first version, then reviewed them. They are judgement calls and live in `rules.config.json`, so they can be changed and are documented in `Docs/SCORECARD_RULES.md`.

9. **Is the verdict reliable?** It is consistent and explainable, not proven predictive. It summarises current fundamentals against fixed thresholds. I have not back-tested it against future returns, and I say so in the app: decision support, not advice.

10. **What is confidence?** Completeness (how much data we had) times agreement (how much the categories pointed the same way). "High" needs both a good agreement score and at least 80% completeness.

11. **What does INSUFFICIENT DATA mean?** Too many evidence items were unavailable to judge fairly, for example a new listing or a bank where some ratios do not apply. We choose to say so rather than guess.

12. **Why are banks or other special cases tricky?** Some ratios, such as current ratio or EBITDA margin, are not meaningful for them. Those items get "not applicable" or "not comparable" statuses and are left out instead of being scored wrongly.

**AI and hallucination**

13. **How do you prevent hallucination?** Four layers. (1) The model only sees the evidence, not the open web. (2) It must answer in a strict JSON shape and cite evidence ids. (3) A validator checks ids exist, every number appears in the cited evidence, and no advice or prediction wording is used. (4) If validation fails, the text is withheld. Not "reduced", withheld.

14. **Can the validator miss something?** Yes. It checks numbers, ids and certain language patterns. It cannot prove that every sentence is a fair reading of the facts. That is why every claim has an evidence chip a person can click.

15. **What is prompt injection and how do you handle it?** News text could contain instructions like "ignore your rules". We pass third-party text wrapped as untrusted data, and the validator rejects outputs that follow injected instructions or attribute opinions to third parties.

16. **Why three models?** Free tiers rate-limit. A chain with backoff and fallback keeps the app working. If everything fails, the verdict is still shown.

17. **Why not let the AI decide BUY/AVOID?** It would be unrepeatable, hard to audit and tempting to over-trust. Rules are transparent.

18. **What is RAG, and how do you use it?** Retrieval-Augmented Generation: find the relevant pieces first, then let the model answer using only them. Ask AI ranks evidence and article chunks with BM25 keywords, optionally blended with Gemini embeddings, and sends only the top matches.

19. **What are embeddings and why optional?** Numbers that represent meaning so similar sentences are close. They need an API call that can hit rate limits, so the app falls back to keyword search automatically.

20. **What does Ask AI refuse?** Advice ("should I buy?"), predictions ("what will the price be?") and anything not in the evidence. Advice questions are refused before any AI call.

**Data and reliability**

21. **What if Yahoo blocks us?** The client treats 429 and crumb/auth errors as rate-limited, backs off, opens a circuit breaker and returns `status: "unavailable"`. The UI shows "Data unavailable" and keeps cached data where valid. It logs one line per minute. There are also environment knobs to poll slower and cache longer. It is still a real risk of using an unofficial source.

22. **Is the price really live?** Yahoo is often delayed 15 minutes for some exchanges. The UI labels each quote Live, Delayed or Closed, and shows the time in the exchange's own time zone.

23. **How do you handle US and Indian stocks differently?** Currency symbols and units (Cr, L Cr for INR, T/B/M for others), exchange time zones, universe lists for peers (Nifty and S&P 500), and Indian market news sources.

24. **How are numbers shown consistently?** Shared helpers in `frontend/src/lib/format.js` and `formatMetric.js`. Amounts of a million or more are compact ($4.92T, ₹19.0 L Cr). Negatives put the sign before the currency symbol.

25. **What is cached, and for how long?** Quotes for seconds, statements for hours, the AI narrative for about 6 hours but only when it passed validation and the evidence has not changed, the last result for 15 minutes. Failures are never cached.

**Engineering**

26. **How is it tested?** About 250 backend tests (pytest, with fakes for Yahoo and the AI providers, so no live calls) with 92-99% line coverage on the core packages; 118 contract tests that call the running server and check shapes, units, error envelopes, CORS headers and the research event order; 44 frontend tests (Vitest); and a Playwright browser run of 281 checks across pages, themes and screen widths, with 96 accessibility scans and zero serious violations; plus ruff and ESLint.

27. **Why mocks?** Tests must be fast, free and repeatable. Live providers change daily and have rate limits.

28. **How do you know the UI works at phone size?** The browser regression runs at 360 px wide and checks for horizontal overflow and takes screenshots.

29. **What is accessibility here?** Visible keyboard focus, keyboard shortcuts (keys 1–7 switch tabs), colour contrast checked with axe-core in both themes, and meaning never carried by colour alone (verdicts use words and symbols).

30. **How is it secured?** Rate limits per route, strict security headers, a CORS allow-list, input validation on symbols, secrets only in `.env`, and the server refuses to start in production with TLS checking disabled or wildcard CORS.

31. **Is it deployed?** Not yet. Configuration files for Render, Vercel and Neon exist and a production-mode local run passes, but it has not been tested on real hosts.

**Hard ones**

32. **What are the main limitations?** Unofficial free data source; fundamentals data from Yahoo can be wrong or missing; the rules are my judgement and not back-tested; the AI chain depends on free quotas; the research result cache is in memory, so it resets on restart; only tested in one browser (Edge).

33. **Why Python, and why was it first written in Node?** The first version was Node so one language ran both the backend and the frontend and the live streams were easy. I then moved the backend to Python because the data-science tools (pandas, back-testing, notebooks) live there and because a course or employer is likely to expect it. The cost was a careful port; the benefit is that the next phase (independent evaluation of the rules on historical data) is natural in Python. The React frontend did not change at all.

34. **What would you do next?** Test deployment on real hosts, store research snapshots in the database, add an independent evaluation of the rules against historical outcomes, and add official index constituent lists.

35. **What was the hardest bug?** Number validation. Early versions let date digits excuse an invented percentage, and headline figures such as "$5 Trillion" lost their suffix. Real model runs exposed both, and tests now cover them.

36. **What would make you distrust a verdict?** Low confidence, many "unavailable" items, or a company type where rules fit badly. The Research tab shows completeness and the full rules table, so you can see exactly why.

37. **How do you know the Python port is equivalent to the Node original?** Three layers. A contract test suite (118 checks) passed against both servers: HTTP status, JSON shape, units, null instead of zero, error envelope, CORS and health headers, SSE event order. A "same input, same output" test fed identical data to both implementations of the evidence builder, scorecard, AI prompt, validator and report and required equal results (it found three JavaScript-versus-Python rounding details). A side-by-side run on seven stocks compared more than 2,300 fields; every difference is explained in `Docs/history/PY_DIFF_REPORT.md` (for example Yahoo's reported zeros, which the Node library turned into "unavailable").

38. **Why not change the frontend when you changed the language?** Because the API is the contract. If the JSON and the event stream are identical, React cannot tell which server answered. That is also what makes the migration safe and reversible.

---

## 9. How to demo it in 5 minutes

Start the app first (see section 10). Open `http://localhost:5173`.

**Part 1: AAPL (about 3 minutes)**

1. **Home (20 s).** Point at the ticker tape, the index tiles and the status bar with the market clocks. Click the S&P 500 tile (amber underline shows it is selected) and try the chart range buttons 1D, 1M, 1Y, MAX.
2. **Search (15 s).** Click the search box, type `AAPL`, press Enter or click the result.
3. **Overview (30 s).** Show the live price and its Live / Delayed / Closed label. Click any number, for example *Market cap*. The evidence drawer opens with source and time. Press Esc to close.
4. **Financials (15 s).** Press `2`. Toggle Annual / Quarterly.
5. **Research (60 s).** Press `5`, click **Run research**. Watch the checklist tick stage by stage: validated, profile, prices, financials, news, peers, evidence, scorecard, narrative. When it finishes, show the verdict badge and confidence, then the category bars. Open the rules table, click one evidence chip such as an ID in a row, and show the formula in the drawer.
6. **Ask AI (30 s).** Press `6`. Ask "What is the debt to equity ratio?" to show a cited answer. Then ask "Should I buy this stock?" to show the refusal.
7. **Report (15 s).** Press `7` and show the printable report ("Print / save as PDF").

**Part 2: TMPV.NS (about 1.5 minutes)**

8. Search `TMPV.NS` (Tata Motors passenger vehicles). Point out that amounts use **Cr / L Cr** and times are in IST.
9. Press `5` and **Run research**. Show a different verdict or confidence, and any items marked "Data unavailable" or "not comparable", which shows the app does not guess.
10. Click **Compare** at the top of the stock page and add `RELIANCE.NS`. Show the normalised chart (all lines start at 0%) and the side-by-side table.

**Closing line (15 s):** "Every number you saw can be traced to a source, the verdict comes from public rules, and the AI is only allowed to explain, not to decide."

**If something fails during the demo:** say what the app says. "Data unavailable" and "Narrative unavailable" are designed states, not crashes. Pressing "Run again" retries.

---

## 10. Commands

```bash
# backend (port 5000)
cd backend && python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt
cd backend && PORT=5000 .venv/Scripts/python -m uvicorn app.main:app --port 5000

# frontend (port 5173), in a second terminal
cd frontend && npm ci && npm run dev

# tests
cd backend && .venv/Scripts/python -m pytest -q && .venv/Scripts/python -m ruff check .
cd frontend && npm test && npm run lint
cd contract && BASE_URL=http://localhost:5000 ../backend/.venv/Scripts/python -m pytest . -q      # backend running
cd frontend && node e2e/final.mjs      # browser regression; both servers must be running
```

Keys: put your Gemini, Groq and Tavily keys in `backend/.env` (the variables are listed in the README). Never commit that file or paste keys into chat.

---

## 11. Glossary

- **API / endpoint.** A URL the frontend calls to get data, e.g. `/api/stocks/AAPL/stats`.
- **Evidence item.** One sourced fact (see section 7).
- **Scorecard.** The rule table that turns evidence into a score and verdict.
- **Narrative.** The AI-written explanation, validated against the evidence.
- **Validator.** Code that rejects an AI answer containing unsupported claims.
- **SSE.** Server-Sent Events: a one-way live stream from server to browser.
- **TTL.** "Time to live": how long a cached answer stays valid.
- **RAG.** Retrieval-Augmented Generation: search first, then answer from what was found.
- **BM25.** A classic keyword ranking formula, used for searching evidence.
- **Circuit breaker.** A guard that stops calling a failing service for a while.
