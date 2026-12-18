# Deploying VERACITY (GitHub private repo, Render, Vercel, optional Neon)

These steps have not been run for you: deployment is prepared but untested. Follow the steps in order. All services below have a free tier; no paid service is required.

**Architecture on the free tier**

```
Browser ──▶ Vercel (static React app, SPA rewrite)
   │
   └──────▶ Render web service (Python 3.13, FastAPI + uvicorn, SSE)  ──▶ Neon Postgres (optional, sslmode=require)
                         │
                         └──▶ Yahoo Finance, Tavily, Gemini, Groq (server-side only; keys never reach the browser)
```

The browser talks to Render **directly** (REST and SSE). Do not proxy SSE through Vercel: Vercel's edge proxy buffers and times out long-lived streams, so `VITE_API_URL` must be the Render URL.

**Neon is optional.** Postgres only holds the Ask AI embeddings table (vectors as plain `double precision[]`, created on demand with raw SQL). Without `DATABASE_URL` the vectors stay in memory and Ask AI falls back to keyword search after a restart. There is no ORM and no migration step.

---

## 0. Before you start

1. Rotate any key that was ever pasted into a chat or a screenshot (Gemini, Tavily, Groq). Keys live only in `backend/.env` (never committed) and in the Render dashboard.
2. Run the secret scan locally (it must print nothing):
   ```
   git grep -nIE "(AIza[0-9A-Za-z_-]{30,}|gsk_[0-9A-Za-z]{30,}|tvly-[0-9A-Za-z_-]{20,}|postgres(ql)?://[^:@/ ]+:[^@/ ]{4,}@)" -- . ":!Docs/DEPLOY.md"
   ```
3. Confirm `backend/.env` is ignored: `git check-ignore -v backend/.env` should print a rule.
4. Never commit a key. If one was ever committed, revoke it at the provider: deleting the file or rewriting history does not make it safe again.

---

## 1. GitHub (private repository)

1. github.com → **New repository** → name `veracity` → select **Private** → do **not** add a README/licence (the repo already has files) → **Create repository**.
2. In the project folder:
   ```
   git remote add origin https://github.com/<you>/veracity.git
   git push -u origin main
   ```
3. Repo **Settings → General → Danger Zone** should still say *Private*.

## 2. Neon Postgres (optional)

Only if you want Ask AI vectors to survive restarts.

1. neon.tech → sign up → **Create project** → name `veracity`, region close to your Render region (e.g. *US West / Oregon*).
2. **Connection details** → copy the connection string (direct or pooled both work; asyncpg connects lazily), e.g. `postgresql://USER:PASSWORD@ep-xxxx.us-west-2.aws.neon.tech/neondb?sslmode=require`. Keep `?sslmode=require`; the app logs a warning in production if it is missing.
3. Put it in `DATABASE_URL` on Render (step 3). The app creates the `chunk_embeddings` table itself on first use. If the database is down, Ask AI quietly keeps vectors in memory.

## 3. Render (backend web service)

1. render.com → sign up with GitHub → **New → Blueprint** → select the `veracity` repo → Render reads `render.yaml` (service `veracity-backend`, root directory `backend`, Python runtime, free plan).
   *Or* **New → Web Service** manually with these settings:

   | Setting | Value |
   |---|---|
   | Runtime | Python |
   | Root directory | `backend` |
   | Build command | `pip install -r requirements.txt` |
   | Start command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"` |
   | Health check path | `/healthz` |

2. **Environment** tab → add (values are not in the repo; every variable is described in the README's "Environment variables" section):

   | Name | Value |
   |---|---|
   | `NODE_ENV` | `production` (the name comes from the original Node backend; it switches on the safety checks) |
   | `PYTHON_VERSION` | `3.13.11` |
   | `CORS_ORIGINS` | *leave a placeholder for now, set in step 5* |
   | `GEMINI_API_KEY`, `GROQ_API_KEY`, `TAVILY_API_KEY` | your keys (all optional; features degrade to "unavailable") |
   | `DATABASE_URL` | optional: the Neon string with `?sslmode=require` |
   | `CACHE_TTL_MULTIPLIER` | `3` |
   | `QUOTE_POLL_MULTIPLIER` | `2` |
   | `YAHOO_RPS` | `4` |

   Do **not** set `PYTHONHTTPSVERIFY=0` or `NODE_TLS_REJECT_UNAUTHORIZED=0` (the server refuses to start in production if TLS verification is disabled).
3. **Create** → wait for the first deploy (the first build is a few minutes: it installs yfinance and its dependencies, pandas and numpy).
4. Open `https://<service>.onrender.com/healthz` → `{"status":"ok",...}`.
   Free web services sleep after ~15 minutes idle; the first request afterwards takes up to a minute (the app shows "Server is waking up…").

## 4. Vercel (frontend)

1. vercel.com → **Add New → Project** → import the `veracity` repo.
2. **Root Directory:** `frontend`. Framework preset: *Vite* (detected; `frontend/vercel.json` already sets the SPA rewrite and cache headers).
3. **Environment Variables:** `VITE_API_URL` = `https://<service>.onrender.com` (no trailing slash, no `/api`).
4. **Deploy.** Note the production URL, e.g. `https://veracity.vercel.app` (no trailing slash).

## 5. Wire CORS

1. Render → your service → **Environment** → set `CORS_ORIGINS` to the **exact** Vercel origin(s), comma-separated, e.g.
   `https://veracity.vercel.app` (add your custom domain too if you have one; no wildcards, no trailing slash, no path).
2. **Save** → Render redeploys. In production the server refuses to start if `CORS_ORIGINS` contains `*` or a malformed origin.
3. Vercel *preview* deployments get different URLs and will be blocked by CORS on purpose; add one only if you need it.

## 6. Smoke test checklist

- [ ] `GET https://<render>/healthz` → `status: ok`
- [ ] `GET https://<render>/api/stocks/AAPL/stats` → `status: ok`, price present
- [ ] Open the Vercel URL → ticker tape and indices fill in; the status bar shows US/IN clocks
- [ ] Search "apple" → AAPL; open it; price flashes/updates (SSE) and the freshness badge shows a label
- [ ] Tabs 1–7 all open; Financials show numbers or "Data unavailable"
- [ ] **Research this company** → checklist ticks stage by stage → Recommendation with verdict, rules, narrative chips
- [ ] Click a number → evidence drawer opens with source and timestamps
- [ ] Report tab → preview, Markdown and HTML download
- [ ] Ask AI → "What is the net profit margin?" answers with citation chips; "Should I buy this?" is refused
- [ ] TMPV.NS: INR amounts show as Cr / L Cr, times in IST
- [ ] Browser console has no CORS errors

## 7. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Browser console: *blocked by CORS policy* / API returns `CORS_FORBIDDEN` | `CORS_ORIGINS` does not exactly match the page origin (scheme, host, no trailing slash) | Set `CORS_ORIGINS` to the exact origin shown in the address bar; redeploy |
| Render deploy fails: *Unsafe production configuration* | `*` or malformed origin in `CORS_ORIGINS`, or TLS verification disabled | Fix the variable named in the log line |
| Everything says *Market data unavailable* / logs show `yahoo.blocked` | Yahoo is rate-limiting or rejecting the shared cloud IP (HTTP 429 / crumb errors) | Wait a few minutes (the circuit breaker retries); lower `YAHOO_RPS` to 2, raise `CACHE_TTL_MULTIPLIER` and `QUOTE_POLL_MULTIPLIER` |
| Logs show `db.unavailable` or `rag.store_*` warnings | Wrong `DATABASE_URL`, missing `sslmode=require`, or Neon project suspended | Copy the string again from Neon; open the Neon dashboard to wake it. Everything else keeps working without a DB |
| First load takes ~1 minute, then works | Render free tier cold start | Expected; the UI shows "Server is waking up". A paid instance or an uptime pinger on `/healthz` avoids it |
| Live price does not tick, only refreshes every 15 s | SSE blocked by a proxy or the API URL points at Vercel | `VITE_API_URL` must be the Render URL; the app falls back to 15 s polling automatically |
| Research stalls at *narrative* and then says unavailable | All LLM tiers failing (quota, 503) | Verdict is still shown (rule-based). Check `llm.attempt` log lines; Groq free tier allows ~8k tokens/min |
| Vercel page refresh on `/stock/AAPL` gives 404 | SPA rewrite missing | `frontend/vercel.json` must be deployed (Root Directory = `frontend`) |
| Indian news shows only "Web search" items | `NEWS_GOOGLE_RSS=false` or Google RSS answers 429 | Set `NEWS_GOOGLE_RSS=true`; Google may rate-limit shared IPs (the backend then reports the source as failed and keeps the others) |

## 8. Limits to know before sharing the URL

- Yahoo Finance data is unofficial and may be delayed; Indian quarterly cash flow is often missing.
- There is no authentication in v1: anyone with the URL can use the app and spend your LLM quota. Per-IP rate limits (research 10/min, Ask AI 20/min) are the only protection. Do not share the URL widely; consider Vercel password protection or Render IP allow-listing.
- The free Render instance has 512 MB RAM and one CPU; the peer universe is built lazily after a restart (first research may skip peers).

---

**History:** this project's backend was first written as a Node service. The Python backend passes the same 118-check contract suite; see `Docs/history/PY_PORT_LOG.md`.
