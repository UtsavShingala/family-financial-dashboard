# Family Financial Dashboard

Corporate-filing intelligence and a family research dashboard for Indian markets.
Design: `docs/00-research-findings.md`, `docs/01-plan.md`, `docs/02-phases.md`.

Layout:
- `src/financial_dashboard` — Python 3.13, FastAPI, uv. Run with `uv run …` from the repo root; never activate `.venv`.
- `web` — Next.js + TypeScript (phase 3).
- `config/` — taxonomy, weights, model ladder, schedules (data, not code).
- `data/` — raw responses, PDFs, EOD files (git-ignored; `DATA_DIR` in `.env`).

Status (2026-09-20): Slice 0, phase 1 and phase 2 built. Put an OpenRouter key in `.env` as `LLM_API_KEY` to switch the
model tier on; without it everything runs on regex and flags what it would have sent. Collectors for BSE filings, BSE scrip master, NSE prices/
delivery, holidays, board meetings, corporate actions, bulk/block deals, AMFI NAV, RSS news and Yahoo 5m bars
all write to PostgreSQL 18 (`DATABASE_URL` in `.env`; leave it empty to fall back to the SQLite file). A scheduler runs them on the
cadences in `config/schedules.yaml`.

Run (from the repo root):
```
uv run financial-dashboard db upgrade                 # create / migrate the database
uv run financial-dashboard process --day 2026-09-18   # sweep BSE, classify, extract, score one day
uv run financial-dashboard collect eod --day 2026-09-18
uv run financial-dashboard collect instruments|holidays|board_meetings|corporate_actions|deals|amfi|rss
uv run financial-dashboard collect bars -s BEML -s HAZOOR
uv run financial-dashboard scheduler                  # run everything on schedule (Ctrl+C to stop)
uv run financial-dashboard reconcile --days 7         # verify counts vs BSE, repair missing days/prices
uv run financial-dashboard outcomes                   # forward returns for scored events
uv run financial-dashboard label-sample               # 30-filing sheet to hand-check extraction
uv run financial-dashboard label-score                # accuracy vs the filled sheet (target >= 85%)
uv run financial-dashboard health                     # last run per job
uv run uvicorn financial_dashboard.api.main:app --reload --port 8000   # http://127.0.0.1:8000/?day=2026-09-18
uv run pytest -q && uv run ruff check src tests
```
Dashboard: `cd web && npm run dev` then http://localhost:3000 (it proxies `/api/*` to the API on port 8000; set
`FAMILY_PASSWORD` in `.env` before exposing it beyond this PC).

Back up the database: `.\scripts\backup_db.ps1` (restore with `restore_db.ps1`).

Start at logon: `.\scripts\install_task.ps1` (elevated PowerShell) or `.\scripts\install_startup.ps1` (no admin).
Log: `data/logs/scheduler.log`.
