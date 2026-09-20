# Phases — from empty skeleton to a working system

Each phase ends with something that runs. Nothing in a later phase starts until the earlier one's
"done when" holds. Weeks are estimates for evenings-and-weekends effort.

## Phase 0 — machine setup (1–2 evenings)
Install: PostgreSQL 17 (native installer, create db `financial-dashboard`), Node 22 LTS (replaces Node 21), `uv sync`,
Cloudflare account + Tunnel agent (used in phase 3), OpenRouter account with the one-time $10 credit.
Set `.env` from `.env.example`. Move photos to the SSD when it arrives; point `DATA_DIR` if desired.
**Done when:** `financial-dashboard --help` runs, Alembic creates an empty schema in Postgres, `node -v` says 22.

## Slice 0 — thin end-to-end first (days 1–3, right after phase 0)
Build one command, `financial-dashboard run-today`, that touches every layer once: fetch today's BSE filings → store →
keep `Award of Order / Receipt of Order` → regex the order value from the PDF text → divide by mcap from the
scrip master → render a one-page list at localhost (company, value, ratio, PDF link). No LLM, no scheduler,
no auth. **Every later phase widens a layer of this running slice; nothing is built in isolation.**
**Done when:** the page shows today's order filings with correct ratios for at least 10 of them.
**Status 2026-09-20: done.** 2026-09-18 → 928 filings, 13 order filings, 10 sized; 3 unsized were a revised re-filing with no value, a non-order misfiled under the category (an MCA regulatory order), and a filing with no disclosed value. Phase 0 remains open on the Postgres password.

## Phase 1 — collectors and scheduler (week 1)
`core/http` (UA/Referer, cookie jar, backoff, route table) · `collect/bse/announcements` (per-day sweep,
NEWSID dedupe, PDF Live→His) · `collect/bse/scrip_master` · `collect/nse/{client,eod,board_meetings,
corp_actions,deals}` · `collect/amfi/nav` (header-based parser) · `collect/news/rss` · `normalise/`
(ISIN join, category cleaning, revision linking) · `jobs/scheduler` · `financial-dashboard collect …` CLI.
The slice now runs by itself every minute on the PC via Task Scheduler.
**Done when:** 7 straight days of clean ingestion; per-day row counts equal BSE's ROWCNT; every filing
has an instrument with ISIN, group and mcap; daily bars load by 19:45 IST.
**Status 2026-09-20: built and verified on one day.** All collectors run and persist (SQLite interim store; Postgres
pending the password). First pass: 5,781 instruments (3,387 with NSE symbol), 928 filings, 3,387 daily bars,
533 corporate actions, 118 deals, 139 news items (44 matched), 14,375 NAVs. Scheduler registers 11 jobs. The
7-day soak starts when the scheduler is left running (Startup-folder launcher or elevated Task Scheduler).
**Hardening added 2026-09-20 (after the first hours of running exposed the gaps):** a `reconcile` job compares
our per-day filing count with BSE's own ROWCNT for the last 7 days, re-sweeps short or missing days, fetches
missing NSE price days and back-fills ISINs; it runs 20 s after scheduler start (catch-up when the PC was off)
and at 00:20 and 06:30 (closing out late-night filings). Scrip master now includes Suspended scrips, instruments
carry `bse_symbol` and `bse_status`, each sweep records `bse_rowcnt` / `complete` / `with_isin`, SQLite waits
30 s for the writer. Known gap: REIT / InvIT filings (~1%) have no instrument because no equity master lists them.

## Phase 2 — understand the filings (week 2)
`config/taxonomy.yaml` from observed strings · `classify/stage1` · `extract/text` (pdfplumber, scan
detection) · `extract/rules/*` (regex per event type) · `extract/llm/*` (OpenAI-compatible provider, ladder
from `models.yaml`, Pydantic schemas) · `extract/evidence` (verbatim span check) · `score/{materiality,
moved,precedent}` · `collect/yf/bars` (5m bars for stage-1 passes) · `measure/outcomes` (nightly).
**Done when:** stage-1 kills ≥80% of volume; on 30 hand-checked order filings the extracted value is right
≥85% of the time and every wrong one was discarded by the evidence check; `/today` data exists in the DB.

**Status 2026-09-20: built.** Taxonomy covers 15 event types taken from a week of live strings (8 with extraction,
7 classify-only). Extraction is tiered: regex, then the model ladder only where it earns its cost (unsized filings,
non-order types, and order wins above 15% of market cap, which get a second opinion). Every model value must be
quoted verbatim from the filing and the number must appear in the quote, or it is discarded and the regex value
stands. The model can also rule a filing out ("order" from a court or ministry), which zeroes its score.
Ladder (IDs verified on OpenRouter): qwen3.8-27b:free → nemotron-3-super-120b:free → deepseek-v4-flash → glm-5.3-flash,
hard cap `LLM_MAX_CALLS_PER_DAY`. With no key set, filings that wanted a model are flagged `needs_llm` and are picked
up automatically by the next sweep once `LLM_API_KEY` exists. Materiality = 0.55·log-scaled ratio + 0.30·event weight
+ 0.15·novelty, weights v2 in config. "Already moved" = move since the close before the reaction day vs the median
EQ stock. `event_outcome` holds 1d/5d/20d returns, filled nightly at 21:15; precedent reads from it.
Not yet measured: the ≥85% extraction-accuracy check on 30 hand-labelled filings — needs the key.
**Follow-ups the same day, from looking at the ranked list on real data:**
- Regex amounts are trusted for the ratio only on ORDER_WIN. Other types need a model value that passed the
  evidence check, and CREDIT_RATING is never sized (the rupee figure there is the rated facility, not an event value).
- DVR share classes (ISIN prefix `IN9`) are left unsized and never alertable; the same filing is sized under the
  ordinary share. Jain Irrigation went from a bogus 288% on the DVR line to 5% on the ordinary share.
- Headline fallback for "Company Update / General" was tested and **not** added: 8 of 774 dropped filings matched an
  order-like headline and most were ROC / GST / NCLT orders. Worth revisiting only once the model can reject those.
- Intraday bars are fetched only for events with materiality ≥ 0.45, to keep Yahoo calls to a handful a day.
- Accuracy tooling: `label-sample` writes `data/out/label_sample_order_win.csv` (30 order filings, extracted value,
  evidence, PDF link, three HUMAN_ columns); `label-score` reports value accuracy and the model's real-order flag.
- Week of 14–20 Sep on the new pipeline: 3,765 filings, 604 passed stage 1 (84.0% dropped), 49 order wins sized,
  249 events with a day-1 outcome.

## Phase 3 — the dashboard (weeks 3–4)
`api/` routers: stock, today/week, results, search · Next.js app in `web/`: `/stock/[symbol]`, `/today`,
`/week`, `/results`, `/search` · shared-password login · Cloudflare Tunnel so family phones can open it.
**Done when:** a family member opens the site on their phone, searches a stock, and sees the header,
filing cards with ratios, "already moved", upcoming events, deals and news.

**Status 2026-09-20: built and verified.** Backend: a `read/` layer of plain functions (events, stock page, calendar,
search, health) behind thin FastAPI routes `/api/today`, `/api/week`, `/api/stock/{symbol}`, `/api/results`,
`/api/search`, `/api/event-types`; shared family password -> signed HttpOnly cookie (`FAMILY_PASSWORD`, open when
unset), login rate-limited; every endpoint answers in < 0.1 s on the live database. The import-layer contract is
now enforced and kept (`uv run lint-imports`); it caught `normalise` importing `classify`, fixed by injecting the
classifier from the pipeline. Frontend in `web/`: Next.js 16.3 + React 19 + Tailwind 4, all requests go through a
`/api/*` rewrite to FastAPI so the cookie is same-origin and one tunnel hostname serves everything. Pages: Today,
Worth a look (week), stock page, Calendar, Search, Login. `tsc` and ESLint clean; all routes returned 200 with no
server errors. "Not traded yet" was wrong wording for BSE-only names and is now "no price data".
Not done here: the Cloudflare Tunnel (needs your Cloudflare account) and a production `next build`.

Run it: `uv run uvicorn financial_dashboard.api.main:app --port 8000` and, in `web/`, `npm run dev` -> http://localhost:3000

## Phase 4 — the track record (weeks 5–6)
`research/backfill` (365 per-day BSE sweeps, PDFs for stage-1 passes, 12 months of EOD files, Nifty 500)
· `research/replay` (stage-1 → regex → LLM on the free/paid ladder) · `research/event_study` (abnormal
1d/5d/20d returns by tier, mcap bucket, in/out of hours, SME vs mainboard, 50/100/150 bps costs; 60-day
intraday sub-study) · `measure/track_record` → panel on `/today` and precedent text on stock pages.
**Done when:** the hit-rate panel is live and the resume sentence can be written with real numbers.
**Decision point:** continue to phase 5+ or stop here with a complete, useful reader.

## Phase 5 — briefs and results day (week 7)
`brief/weekly` (grounded, source-linked) · results-day pipeline: 15 s polling of the scrip on meeting day,
table extraction, YoY/QoQ diff on the card · `/results` calendar goes live with historical post-result moves.

## Phase 6 — volatility context (week 8)
`score/garch` (GJR-GARCH(1,1)-t, weekly refit, `arch`) · "this move is 2.8σ" on cards · T−1 results note
with expected move · vol-regime badge. Needs the `quant` extra in pyproject.

## Phase 7 — IPO module (week 9)
`ipo/` calendar sync from NSE issues + `ipo-detail` · `registrars.yaml` routing · application entry UI ·
allotment-day page with deep links · CDSL credit-email signal (read-only Gmail label).

## Phase 8 — portfolio and calendar (week 10)
`portfolio/` holdings CSV import · benchmark attribution vs Nifty 50/500 with the same cash flows ·
concentration and correlation · block-bootstrap Monte Carlo VaR/ES · calendar of ex-dates, FD maturities,
SIPs, advance tax · AMFI NAV for MFs.

**Status (2026-09-21): step 1 of 3 built, pulled ahead of the IPO module.** One shared family
portfolio, no per-person login: `holding` table (one row per purchase, optional `owner` tag),
`portfolio/holdings.py` (pure position and totals maths, plus add/update/delete),
`read/portfolio.py`, routes under `/api/portfolio`, and the `/portfolio` page with manual entry.
Holdings not on NSE have no price and are left out of value and profit rather than counted as zero.
Still to do: step 2, a "My stocks" filter on Today, Worth a look and Calendar, plus concentration;
step 3, CSV import and return against Nifty (needs an index-history collector).

## Phase 9 — pre-open and index IV (week 11)
`collect/nse/preopen` at 09:13 → gap board for names flagged the previous evening · NIFTY option chain
via `option-chain-v3` → IV surface, variance risk premium.

## Phase 10 — notifications, last (week 12)
`notify/telegram` behind the `Notifier` interface; WhatsApp and email later if wanted. Strict daily cap,
ratio-first wording, every message links back to the stock page.

## Phase 11 — other markets (optional, after phase 4 has produced results)
The pipeline is exchange-agnostic after `normalise/`; a market is a collector set plus a taxonomy file.
US via SEC EDGAR is the natural first addition: official free API (User-Agent with contact email, ~10 req/s,
no cloud blocking), 8-K item codes (1.01 material agreement, 2.02 results, 5.02 KMP change) act as a
built-in stage-1, prices from the existing yfinance collector. Estimated one week: `collect/sec/`,
`config/taxonomy_us.yaml`, an `exchange` column on `instrument`. Expect a useful reader, not a drift edge —
US large caps are absorbed in seconds.

## Standing rules across all phases
- Raw responses and filtered PDFs are stored forever; nothing is re-derived from memory.
- `research/` reads only through `db/pit`. Import-linter enforces the layer order on every commit.
- Every parser asserts its header/schema and fails loudly (AMFI and bhavcopy both changed format recently).
- Weights, taxonomy, model ladder and schedules are config files, never code.

## Database: moved to PostgreSQL 18 on 2026-09-20
The forgotten `postgres` password was reset through a temporary `trust` rule in `pg_hba.conf` (restored after),
and a `financial_dashboard` role and database were created. The same four Alembic migrations ran unchanged on
Postgres. `financial-dashboard db copy-from-sqlite --to <url>` copied all 14 tables row for row (about 67,000
rows, 29 MB). Two things the copy had to get right, both verified afterwards: SQLite stores no time zone, so
filing times and price bars were re-labelled IST and bookkeeping columns UTC (BEML 09:17, Methodhub 17:19, the
in-hours flag agrees on all 3,773 filings); and `announcement.revision_of` can point at a higher id, so links go in
a second pass (425 of 425 survived). Postgres enforced a length SQLite never did: AMFI option names reach 84
characters against a declared 40, fixed by migration `b17cf8ab7402` and a guard in the collector.
`.env` now holds the Postgres URL; emptying `DATABASE_URL` falls back to the SQLite file, which is kept as it was
at the moment of the switch. Backups: `scriptsackup_db.ps1` (pg_dump, keeps 14) and `scriptsestore_db.ps1`.

## Machine health — read before any heavy job
On 2026-09-20 this laptop (HP 15s-fr5xxx, BIOS F.19 of 2023-07) blue-screened four times: 0x3B, 0x7E, 0x13A, 0x50 —
four different kernel memory faults, one of them six minutes after a reboot with nothing of ours running. RAM is a
mismatched pair (Samsung 4 GB + Crucial 16 GB). A user program cannot cause a bugcheck; this is RAM or a driver, and
load only makes it surface. Until the memory test is clean: no 12-month backfill, no parallel jobs, keep the nightly
DB copy in `data/backup/`. SQLite passed `quick_check` after all four crashes.
