# Cut-over: make the Python backend the only backend

**Status: prepared, NOT executed.** Run this yourself (or say "cut over") once you have verified the Python backend. Nothing here has been run against the repository.

Preconditions (all must be true):

1. `python-backend` branch is reviewed and merged (or you are on it).
2. Both backends were run side by side and the checks in "Verify before cutting over" pass.
3. You have a clean working tree: `git status` shows nothing to commit.

---

## 0. Verify before cutting over (5 minutes)

```bash
# terminal 1: Node reference on :5000
cd backend && npm ci && npm start
# terminal 2: Python on :5001 (CORS allows the frontend dev servers)
cd backend-py && python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt     # Windows; on macOS/Linux: .venv/bin/python
CORS_ORIGINS=http://localhost:5173,http://localhost:5175 PORT=5001 ENV_FILE=../backend/.env .venv/Scripts/python -m uvicorn app.main:app --port 5001
# terminal 3: contract + unit tests + side-by-side diff
cd contract && BASE_URL=http://localhost:5000 ../backend-py/.venv/Scripts/python -m pytest . -q     # Node: 118 pass
cd contract && BASE_URL=http://localhost:5001 ../backend-py/.venv/Scripts/python -m pytest . -q     # Python: 118 pass
cd backend-py && .venv/Scripts/python -m pytest -q && .venv/Scripts/python -m ruff check .
python scripts/diff_backends.py                      # rewrites Docs/history/PY_DIFF_REPORT.md and PY_DATA_COVERAGE.md
cd frontend && API_URL=http://localhost:5001 node e2e/with-api.mjs final.mjs                         # browser regression against Python
```

## 1. Tag the last Node state (rollback anchor)

```bash
git tag node-final
git tag -l node-baseline node-final         # both should exist (node-baseline = before the port started)
```

## 2. Do it on a branch

```bash
git checkout -b cutover-python
```

## 3. Keep what the Python backend needs from `backend/`

```bash
# the owner-supplied index lists (only if you added CSVs; the folder README moves too)
git mv backend/config/universe/*.csv backend-py/config/universe/ 2>/dev/null || true
# (assets/fonts and rules.config.json are already copied into backend-py)
```

## 4. Replace `backend/` with the Python backend

```bash
git rm -r -q backend
git mv backend-py backend
```

Windows PowerShell equivalent: `git rm -r -q backend; git mv backend-py backend`.

Things that move with the rename and need **no** edit: `app/data/rules.config.json`, `assets/fonts`, `requirements*.txt`, `pytest.ini`, `ruff.toml`, `.env.example`.

## 5. Fix the references

| File | Change |
|---|---|
| `render.yaml` | `git rm render.yaml && git mv render-py.yaml render.yaml`, then change `rootDir: backend-py` to `rootDir: backend` and the service name if you like |
| `.gitignore` | replace `backend-py/...` lines with `backend/.venv/`, `backend/.env`, `backend/data/` (the old `backend/data/` line stays valid) |
| `eslint.backend.config.mjs` | delete it (it linted the Node code) |
| `contract/test_contract.py`, `contract/capture.py` | no change (they take a URL) |
| `contract/gen_logic_golden.js`, `contract/logic_golden.json`, `backend/tests/test_logic_vs_node.py` | these compare against the Node code, which no longer exists: delete `contract/gen_logic_golden.js` and `backend/tests/test_logic_vs_node.py`, keep `logic_golden.json` only as a frozen record or delete it too |
| `backend/tests/test_evidence_scorecard.py::test_rules_config_identical_to_node_copy` | self-skips when `backend/src` is gone; delete it for tidiness |
| `scripts/diff_backends.py` | delete (needs two backends) |
| `frontend/` | no change (it only needs `VITE_API_URL`), except `frontend/vite.config.js` dev proxy target stays `http://localhost:5000`: start the Python backend with `PORT=5000` |
| `README.md`, `Docs/DEPLOY.md`, `Docs/ARCHITECTURE.md`, `Docs/EXPLAIN.md` | replace the "Python backend (alternative)" sections by the Python instructions only; remove Node/Prisma/Neon-migration steps (Neon is now optional: only for the embeddings table) |
| Root run scripts | none exist today; the run commands are in the README |

Search for leftovers: `git grep -n "npm \(ci\|start\|test\)" -- ':!frontend' ':!Docs/screenshots'` and `git grep -n "backend-py"`.

## 6. Run everything once more

```bash
cd backend && python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt
cd backend && .venv/Scripts/python -m pytest -q && .venv/Scripts/python -m ruff check .
cd backend && PORT=5000 .venv/Scripts/python -m uvicorn app.main:app --port 5000        # terminal 1
cd frontend && npm test && npm run lint && npm run dev                                 # terminal 2
cd contract && BASE_URL=http://localhost:5000 ../backend/.venv/Scripts/python -m pytest . -q   # terminal 3 (expects 118 pass)
cd frontend && node e2e/final.mjs                                                       # full browser regression
```

## 7. Commit and merge

```bash
git add -A
git commit -m "chore: Python (FastAPI) backend replaces the Node backend (tag node-final keeps the old one)"
git checkout main && git merge --no-ff cutover-python
```

## 8. Redeploy (Render)

1. In the Render dashboard create a **new** web service from the repo (blueprint `render.yaml`, which is now the Python one). Free tier, Python runtime, region unchanged.
2. Copy the environment variable **values** from the old Node service (CORS_ORIGINS, GEMINI_API_KEY, GROQ_API_KEY, TAVILY_API_KEY). `DATABASE_URL` is optional now.
3. Health check path `/healthz`. First request after sleep takes up to a minute (the frontend already shows a "server is waking up" banner).
4. Point `VITE_API_URL` on Vercel at the new service URL and redeploy the frontend, then run the smoke checklist in `Docs/DEPLOY.md`.
5. Keep the old Node service stopped (not deleted) for a few days.

## Rollback

Fast (before anything is pushed): `git checkout main && git branch -D cutover-python`.

After merging: `git revert -m 1 <merge-commit>` and redeploy; or restore the old backend into a working tree with `git checkout node-final -- backend` (this recreates `backend/` as it was) and use the old `render.yaml` from the tag: `git checkout node-final -- render.yaml`.

After deploying: switch `VITE_API_URL` on Vercel back to the Node service URL (kept stopped, not deleted) and start that service.

## Known differences to expect after cut-over (also in `Docs/history/PY_PORT_LOG.md`)

- Statement tables no longer include the empty padding periods Yahoo returned for the oldest columns (Node showed dashes).
- Reported zeros (for example repayment of debt `0`) are shown as `0` instead of "Data unavailable".
- JSON-schema error *text* inside rejected-claim reasons differs slightly (cosmetic).
- Per-IP rate limits use the real client IP behind Render's proxy (`--proxy-headers`); Node used the proxy's address.
