# Implementation plan (v1.2 — research-first, family-facing)

Companion to `00-research-findings.md`. Nothing here is implemented yet.

## 0. What we are building

A private web dashboard for the family that answers, for any Indian listed stock, **"what is going on
with this company, how big is it, and has the market already reacted?"** — in one screen, in plain
language, within minutes of the filing. On top of that, a daily **"worth a look"** list ranked by how
material the news is for the company's size, and a short weekly brief per watch-list stock.

It is a research tool, not a signal engine. It does not predict direction, and the dashboard says so on
the page where it shows its own track record. What it does is remove the hour of Googling and the
Telegram-group noise between "something was filed" and "I understand it".

Alerts (Telegram / WhatsApp / email) are the **last** phase. Until then the dashboard is the product.

## 1. Decisions taken (change any before week 0)

| # | Decision | Why |
|---|---|---|
| D1 | **Web dashboard first, notifications last.** Next.js UI ships in week 3, not week 6. | Family access is the point; a page beats a message stream |
| D2 | **Everything runs on this PC for v1**; the UI is reachable on the home network (and via Tailscale for family phones). | NSE blocks datacenter IPs; home IP verified working |
| D3 | **PostgreSQL 17 native Windows installer**, SQLAlchemy 2 + Alembic. Supabase and Railway were considered and deferred: Supabase free tier is 500 MB (the DB passes that in 1–3 months) and Pro is $25/mo; Railway has no India region and cannot run the NSE collectors anyway; both add a network hop between the collectors on this PC and the DB. Revisit only if PC uptime becomes the problem, and then compare against a ₹400–500/mo Indian VPS first. | No Docker/WSL installed; local DB keeps the 12-month replay fast and the data under your control |
| D4 | **Python 3.13 + uv** monorepo; `src/` layout; strict `collect / classify / extract / score / research / api` split | Already installed |
| D5 | **Provider-agnostic extraction via the OpenAI-compatible chat API** (base URL + model name in config, like ParcelPilot). Tiered: regex → cheapest small model with JSON schema (GPT-5 nano / Gemini 2.5 Flash-Lite / an OpenRouter `:free` model) → escalate to a mid model (Haiku 4.5 / Sonnet 5 / Gemini Flash) only when the verbatim evidence check fails. One call per filing, no agent loop, no history. | Cost is dominated by call shape, not vendor; small models are adequate for ratio extraction when evidence is verified |
| D6 | **BSE is the primary filing feed**; NSE for ISIN, board meetings, corporate actions, bulk/block, IPO | Clean categories, per-day lossless sweeps, no cookie dance |
| D7 | **sec_bhavdata_full is the primary EOD price file** (VWAP + delivery); UDiFF only for ISIN | UDiFF lacks VWAP |
| D8 | **News = RSS context only**, matched to a stock and shown beside its filings; never a trigger | Spec §9; pump-and-dump vector otherwise |
| D9 | **Every suggestion carries three things: the ratio (event size ÷ market cap), what happened the last N times, and how much the stock has already moved since the filing.** No buy/sell wording. | Honest, and it is what a family member actually needs to decide |
| D10 | **SME (groups M/MT) and T/XT/Z scrips are shown with a warning badge and excluded from the "worth a look" list by default** | Lot-size trading, thin liquidity |
| D11 | **IPO allotment: manual entry primary**, registrar deep link auto-routed from NSE `ipo-detail`; CDSL credit email = "allotted" signal only | No ASBA mail in this Gmail; UPI-ASBA sends none on non-allotment |
| D12 | **Measurement at daily granularity for the 12-month backfill**; 5m intraday only for the trailing 60 days and everything captured live | Free intraday history is capped |
| D13 | **Node 22 LTS** for the frontend; shared family password + JWT for auth | Node 21 is EOL |
| D14 | Order-book imbalance polling dropped from v1 | Route moved, 403 today |

## 2. The research surface (what the family sees)

### 2.1 Stock page — `/stock/<symbol>`
1. **Header**: name, BSE group + SME/T badge, sector, market cap, price, 1d/1w/1m change, 52-week range,
   delivery % (today vs 20-day average), close vs VWAP. One line of plain English: "Smallcap, ₹560 cr, thin liquidity."
2. **What happened** — filings timeline, newest first. Each card: BSE sub-category, the extracted fact
   ("Order worth ₹161 cr from an international client, 18 months"), the **ratio** ("= 141% of market cap"),
   materiality tier, in-hours/after-hours badge, link to the PDF, the evidence sentence quoted verbatim.
   Revised filings collapse into the original.
3. **Has it already moved?** — price since the filing vs Nifty 500, in words: "Up 9% in 2 days since the
   order filing; the last 5 similar filings for this company were followed by a median +3% over 5 days and
   2 of 5 gave it all back within a week."
4. **Coming up** — next board meeting (from NSE), purpose, and how the stock moved on its last 4 results.
   Record dates, dividends, splits, buybacks from the corporate-actions feed.
5. **Who is trading** — bulk/block deals with the counterparty name and a "known institution" tag.
6. **News** — RSS items matched to the company (context strip, no scoring).
7. **Weekly brief** — 5 sentences generated from items 2–6 only, with every claim linked to its source
   card. Regenerated when a new filing lands. Never mentions direction.

### 2.2 "Worth a look" — `/today` and `/week`
Ranked list of stocks with the most material events in the window. Each row: symbol, event, ratio,
how much it already moved, liquidity badge, one-line reason. Filters: mainboard only (default), min mcap,
event type. Capped at ~10 rows so it stays readable. **Beside the list, the track record**: for each
materiality tier, what the median 1d/5d/20d move after similar events has been over the backfill, and
the hit rate — the number is the honesty guard for the whole page.

### 2.3 Results calendar — `/results`
Next 14 days of board meetings for the watch list and for the universe, with each stock's historical
post-result move and (v2) its GARCH σ forecast. Results-day cards update within minutes of the filing
with revenue / EBITDA / margin / PAT and YoY / QoQ.

### 2.4 Search — any symbol, ISIN or company name; recent filings across the universe by sub-category.

### 2.5 Later pages
IPO tracker (calendar, applications, allotment day with deep links) · Portfolio (benchmark attribution,
concentration, Monte Carlo risk, calendar of ex-dates / FD maturities / SIP / tax) · Pre-open gap board at 09:13.

## 3. Architecture

```
 ┌── COLLECT (this PC) ─────────────────────────────────────────────────────┐
 │ bse_announcements   60 s in-hours / 5 min after-hours, per-day sweep,     │
 │                     NEWSID dedupe, PDF (AttachLive→AttachHis)             │
 │ bse_scrip_master    daily: SCRIP_CD → ISIN, group, mcap, industry         │
 │ nse_board_meetings  daily  · nse_corp_actions daily · nse_bulk_block daily│
 │ nse_eod             19:30 IST: sec_bhavdata_full + UDiFF (ISIN) + holidays│
 │ yf_intraday         5m bars for stage-1 passes (60-day window)            │
 │ news_rss            hourly, 4–6 sources, name-matched to instrument       │
 │ nse_preopen 09:13 · amfi_nav daily · nse_ipo daily                        │
 └───────────────────────────────┬──────────────────────────────────────────┘
                                 ↓ Postgres (bitemporal)
 ┌── PROCESS ───────────────────────────────────────────────────────────────┐
 │ stage1  exact (category, subcategory) whitelist + headline regex          │
 │ stage2  pdfplumber → Haiku structured output → verbatim evidence check    │
 │ enrich  ratio to mcap, event weight, "already moved" from bars, precedent │
 │         lookup (same company / same bucket), [GARCH σ in v2]              │
 │ brief   Haiku weekly brief per watch-list stock, grounded on stored cards │
 └───────────────────────────────┬──────────────────────────────────────────┘
                                 ↓
 ┌── SERVE ─────────────────────────────────────────────────────────────────┐
 │ api      FastAPI read endpoints  ·  web  Next.js (from week 3)            │
 │ measure  nightly outcome rows → track-record tables shown on /today       │
 │ notify   (last phase) Telegram / WhatsApp / email behind one interface    │
 └──────────────────────────────────────────────────────────────────────────┘
```

Rules kept from the spec: services talk only through Postgres; logic in plain functions; `research/`
reads point-in-time data through one accessor; raw PDFs and JSON stored forever.

## 4. Repository layout

Rule that keeps it extension-proof: **data flows one way, left to right — collect → normalise → classify →
extract → score → serve — and a module may import only from modules to its left, plus `core`.** Every
external thing (a data source, a model provider, a notifier, a storage backend) is a plugin behind one small
interface in `core/`, registered by name, chosen by config.

```
family-financial-dashboard/
├── pyproject.toml        one uv project, package "financial_dashboard" (run with `uv run …`, never activate .venv)
├── .env.example                   every secret and switch, documented
├── docs/                          00-research-findings, 01-plan, ADRs (decision records)
├── config/
│   ├── taxonomy.yaml              BSE/NSE category → event_type map (data, not code)
│   ├── weights.yaml               materiality weights, versioned
│   ├── models.yaml                the LLM ladder: task → [model, fallback…]
│   ├── registrars.yaml            IPO registrar → deep-link routing
│   └── schedules.yaml             job cadences
├── src/financial_dashboard/
│   ├── core/                      the only shared code; no business logic
│   │   ├── settings.py            pydantic-settings; reads .env + config/
│   │   ├── interfaces.py          Source, Extractor, LLMProvider, Notifier, PriceStore (Protocols)
│   │   ├── registry.py            name → implementation lookup for every interface
│   │   ├── http.py                one client: UA/Referer, cookie jar, backoff, route table
│   │   ├── time.py                IST, market hours, holiday calendar
│   │   └── logging.py
│   ├── db/
│   │   ├── models/                SQLAlchemy models, one file per domain (market, filings, ipo, portfolio)
│   │   ├── session.py
│   │   ├── pit.py                 point-in-time accessor (the only way research/ reads data)
│   │   └── alembic/               migrations
│   ├── collect/                   one file per source; each writes raw rows + raw files, nothing else
│   │   ├── bse/  announcements.py  scrip_master.py  ipo.py
│   │   ├── nse/  announcements.py  board_meetings.py  corp_actions.py  deals.py  eod.py  preopen.py  ipo.py
│   │   ├── amfi/ nav.py
│   │   ├── yf/   bars.py
│   │   └── news/ rss.py
│   ├── normalise/                 raw → canonical: symbol/ISIN resolution, category cleaning, dedupe, revisions
│   ├── classify/                  stage-1: taxonomy lookup + headline rules → event_type or drop
│   ├── extract/
│   │   ├── text.py                pdfplumber; scanned-PDF detection
│   │   ├── rules/                 regex extractors per event_type (first tier)
│   │   ├── llm/                   providers/openai_compat.py, ladder.py, prompts/, schemas/ (pydantic per event_type)
│   │   └── evidence.py            verbatim-span check; discards unsupported fields
│   ├── score/                     materiality, ratio-to-mcap, already-moved, precedent lookup, [garch/]
│   ├── brief/                     grounded weekly summaries from stored cards
│   ├── measure/                   nightly outcome rows, track-record tables
│   ├── research/                  backfill, replay, event study — reads only via db.pit
│   ├── ipo/                       calendar sync, applications, registrar routing, allotment signals
│   ├── portfolio/                 holdings import, attribution, concentration, monte_carlo, calendar
│   ├── notify/                    base + telegram.py (+ whatsapp.py, email.py later)
│   ├── api/                       FastAPI: routers/ (stock, today, results, search, ipo, portfolio), schemas/ (response models)
│   ├── jobs/                      scheduler.py + one thin job file per pipeline stage; jobs only call module functions
│   └── cli.py                     `financial-dashboard collect bse --date …`, `financial-dashboard backfill …`, `financial-dashboard replay …`
├── web/                      Next.js + TypeScript
│   ├── app/                       routes: /stock/[symbol], /today, /week, /results, /search, /ipo, /portfolio
│   ├── components/                cards, tables, badges — no data fetching inside
│   ├── lib/api.ts                 the only place that calls FastAPI; typed from api/schemas
│   └── types/                     generated from the API's OpenAPI spec
├── data/                          git-ignored; path configurable (external SSD)
│   ├── raw/<source>/<date>/       every response as received
│   ├── pdf/<yyyy>/<mm>/           filtered filing PDFs
│   └── eod/                       bhavcopy + delivery CSVs, kept forever
├── tests/
│   ├── unit/                      one folder per module, fixtures from real captured responses
│   ├── fixtures/                  sample BSE JSON, PDFs, bhavcopy rows (small, checked in)
│   └── integration/               live-endpoint smoke tests, opt-in
└── scripts/                       one-off operational scripts (install, backup, restore)
```

How each future change lands in exactly one place:

| You want to… | Touch |
|---|---|
| Add a data source (say, BSE bulk deals) | `collect/bse/deals.py` + a row in `config/schedules.yaml` |
| Add an event type (say, BUYBACK) | `config/taxonomy.yaml`, `extract/rules/buyback.py`, `extract/llm/schemas/buyback.py`, a weight in `weights.yaml` |
| Change or add an LLM provider | `config/models.yaml`; a new provider file only if it is not OpenAI-compatible |
| Add a notifier (WhatsApp, email) | `notify/whatsapp.py` implementing `Notifier`, registered by name |
| Add a dashboard page | `api/routers/x.py` + `web/app/x/` |
| Move the DB to a VPS | connection string in `.env` |
| Move data files to the SSD | `DATA_DIR` in `.env` |
| Swap a scraper for an official feed | replace one file in `collect/`; nothing downstream notices |

Three guardrails enforced from day one: an import-linter rule for the left-to-right dependency order;
`research/` may import `db.pit` but never `db.session`; and no module except `collect/` may make an HTTP call.

## 5. Schema (changes vs. the spec)

- `instrument`: + `bse_scrip_cd`, `bse_group`, `is_sme`, `mcap_cr`, `mcap_as_of`, `sector`. ISIN joins everything.
- `announcement`: + `source`, `category_norm`, `subcategory_norm`, `pdf_sha256`, `text_extracted`, `in_market_hours`, `revision_of`.
- `announcement_extract`: spec fields + `evidence_verified`, `prompt_version`.
- `announcement_score`: `order_to_mcap`, `event_weight`, `materiality_score`, `tier`, `moved_since_pct`, `moved_vs_nifty_pct`, `precedent_json` (last N similar events and their 5d moves), `weights_version`.
- `stock_brief`: `instrument_id`, `week`, `text`, `source_card_ids[]`, `model`, `generated_at`.
- `news_item`: `instrument_id`, `source`, `title`, `url`, `published_at`, `matched_by`.
- `bulk_block_deal`: NSE fields + `counterparty_norm`, `is_known_institution`.
- `alert_outcome` → renamed `event_outcome` (filled for every scored event, not only alerts): daily fields always; intraday fields when 5m bars exist.
- `weights_config` versioned; drop `orderbook_snapshot`.
- `ipo`: + `registrar_url`, `series`, `sponsor_bank`, `upi_cutoff`; `ipo_application.source` + `CDSL_EMAIL`.

## 6. Build order

### Week 0 — foundations (2–3 days)
uv project, ruff + pytest, Postgres 17, Alembic baseline, Node 22, `.env`, a `/health` endpoint.

### Week 1 — collect everything, show nothing
BSE sweeper (per-day pagination, dedupe, PDF Live→His), scrip master, NSE client with route table and
cookie reset, EOD job (sec_bhavdata_full + UDiFF ISIN + holidays), board meetings, corporate actions,
bulk/block via the new `historicalOR` route, RSS collector, 5m-bar capture for provisional whitelist.
Exit: 7 days clean; counts equal ROWCNT.

### Week 2 — understand the filings
Stage-1 taxonomy table and normaliser (measure % killed). Stage-2 Haiku extraction for ORDER_WIN,
ACQUISITION, CREDIT_RATING, FUND_RAISE, RESULT with verbatim evidence check. Materiality v1 =
`0.55·z(order_to_mcap) + 0.30·event_weight + 0.15·first-time/repeat flag`, versioned weights.
"Already moved" computed from bars. Precedent lookup (same company, same sub-category; same bucket).

### Weeks 3–4 — the dashboard
FastAPI read endpoints, then Next.js: stock page (§2.1 items 1–6), `/today` and `/week` with the
liquidity filter, results calendar (next 14 days), search. Shared-password auth. Reachable from family
phones via Tailscale. The track-record panel shows "not enough data yet" until week 6.

### Weeks 5–6 — the track record (credibility for every suggestion)
Backfill 12 months of BSE filings (365 per-day sweeps), PDFs for stage-1 passes, 12 months of
sec_bhavdata_full, Nifty 500 closes. Replay stage-1 → stage-2 (Batch API, ≈ $50–100) → score.
Event study: abnormal 1d/5d/20d returns by materiality tier, mcap bucket, in/out of hours, SME vs mainboard,
with 50/100/150 bps cost scenarios. 60-day intraday sub-study for `captured_pct`. Feed the tables into
`/today`'s track-record panel and into the precedent text on each stock page.

### Week 7 — weekly brief + results-day cards
Grounded weekly brief per watch-list stock (Haiku, sources linked). Results-day pipeline: 15 s polling of
the scrip on meeting day, table extraction (pdfplumber → LLM fallback), YoY/QoQ diff on the card.

### Week 8 — GARCH context
GJR-GARCH(1,1)-t weekly refit; "this move is 2.8σ" on cards; T−1 results note with expected move;
vol-regime badge.

### Week 9 — IPO module
Calendar from NSE issues + `ipo-detail`, registrar routing table, application entry, allotment-day page
with deep links, CDSL credit-email watcher (read-only label).

### Week 10 — portfolio + calendar
Holdings CSV import, benchmark attribution vs Nifty 50/500 with the same cash flows, concentration,
correlation, block-bootstrap Monte Carlo VaR/ES, calendar of ex-dates / FD maturities / SIPs / advance tax. AMFI NAV.

### Week 11 — pre-open gap board, index IV surface (NIFTY only, `option-chain-v3`).

### Week 12 — notifications, last
One notifier interface. Telegram first (free, no templates); WhatsApp Cloud API and email digest behind
the same interface if the family wants them. Strict cap, ratio-first wording, links back to the stock page.

## 7. Out of scope
GMP · generic RSI/momentum · tick storage · auto-trading · websockets · captcha-solving · Heston · Go/C++ ·
general news sentiment scoring · order-book imbalance (v1) · buy/sell recommendations in any wording.

## 8. Risk register

| Risk | Mitigation |
|---|---|
| NSE route/fingerprint churn (three routes moved in a year) | One client with a route table, cookie reset on 403/421, health page + startup check; BSE carries the core |
| Akamai reputation block from over-polling | ≥60 s BSE, ≤3 rps NSE, backoff, stop-for-hours on repeated 403 |
| PC asleep / Windows update in market hours | Power settings, Task Scheduler "run whether logged on", idempotent per-day catch-up sweep |
| Results-season burst (4,500 filings/day) | Pagination to ROWCNT; stage-1 is a dict lookup; LLM only on whitelist |
| LLM hallucination in extraction or briefs | Verbatim evidence check; briefs generated only from stored cards and every sentence linked; prompt version stored |
| Family reads a "worth a look" row as a buy call | D9 wording rules; track-record panel on the same page; "already moved" shown first |
| Look-ahead in the event study | Bitemporal columns; point-in-time accessor; mcap snapshots dated |
| AMFI / bhavcopy format drift (both changed within 26 months) | Header-based parsers; schema assertions that fail loudly |
| Overfitting materiality weights | Versioned weights, 3-month holdout |

## 9. Open items (verify during build, not blockers)
- Free TTM-revenue source for smallcaps (NSE financial-results endpoint or the last four result filings) → enables `order_to_revenue`.
- Whether an Indian-region VPS passes NSE's Akamai rules, before moving the UI off this PC.
- Which 4–6 RSS sources are worth matching (Moneycontrol, ET Markets, Business Standard, exchange press releases).
- Haiku vs Sonnet on results tables (30 hand-labelled filings in week 7).

## 10. Costs, storage, family access

**LLM calls.** Two uses: stage-2 extraction and the optional weekly brief. Call shape is what matters:
one call per filing, ~3k tokens in / ~200 out, no conversation history, no tool loop (ParcelPilot's ₹300 came
from up to 12 model calls per chat turn, each resending a 6 KB system prompt + 25 chunks + history on
Gemini 3.7 Flash at $0.75/$3.75 per MTok — ~10× the tokens per unit of work). Cost controls, in order:
(1) only filtered categories reach a model (~60–80/day); (2) local text in, never PDF pages; (3) regex first;
(4) results tables only for holdings + watch list; (5) briefs only for the watch list.

Cost per 1,000 filings (3M in / 0.2M out), Sept 2026 list prices, USD:

| Model | In / Out per MTok | Per 1,000 filings | 70/day, per month |
|---|---|---|---|
| OpenRouter `:free` (DeepSeek V4 Flash, Qwen3.8 27B, GLM 5.2 are on the free list) | $0 | $0 | ₹0 — 20 req/min, 50 req/day, or 1,000/day after a one-time $10 credit |
| GPT-5 nano | $0.05 / $0.40 | $0.23 | ≈ ₹40 |
| Gemini 2.5 Flash-Lite | $0.10 / $0.40 | $0.38 | ≈ ₹70 |
| DeepSeek V4 Flash | ~$0.14 / $0.40 | $0.50 | ≈ ₹90 |
| GLM-5.3-Flash (Z.ai) | $0.15 / $0.50 | $0.55 | ≈ ₹100 |
| DeepSeek V3.2 | $0.21 / $0.31 | $0.69 | ≈ ₹120 |
| MiniMax M2.7 | $0.21 / $0.84 | $0.80 | ≈ ₹140 |
| Qwen3.6 Flash | $0.19 / $1.13 | $0.80 | ≈ ₹140 |
| GPT-5 mini | $0.25 / $2.00 | $1.15 | ≈ ₹200 |
| Kimi K2.5 | $0.60 / $3.00 | $2.40 | ≈ ₹420 |
| Gemini 3.7 Flash | $0.75 / $3.75 | $3.00 | ≈ ₹530 |
| Claude Haiku 4.5 | $1.00 / $5.00 | $4.00 | ≈ ₹700 |

Default ladder: regex → OpenRouter free (DeepSeek V4 Flash:free, fallback Qwen3.8 27B:free) → paid
MiniMax M2.7 or DeepSeek V4 Flash on OpenRouter when the free endpoint is rate-limited or the evidence
check fails → Sonnet 5 / Gemini Flash only for the weekly brief and messy results tables. All via one
OpenAI-compatible client; provider and model are config. Filings are public documents, so provider data
policy is not a concern for extraction. Prices are Sept 2026 list prices from public trackers and will drift.

Regex-first roughly halves whichever row you pick. Start on the free/nano tier; the evidence check makes a
cheap model safe because a wrong extraction is discarded, not displayed. The dashboard functions with the
model off. No GPU on this PC, so no local model.

**Database.** Postgres on this PC, nightly dump. Per year: filing metadata + raw JSON ~0.5 GB, extracted
text for every filing ~4 GB, EOD bars ~0.1 GB, event-window 5m bars ~0.2 GB, AMFI ~0.3 GB. **PDFs are the
only large item**: all filings ≈ 150 GB/yr, stage-1 passes only ≈ 25 GB/yr. C: has 43 GB free → keep PDFs
for stage-1 passes only, text for the rest, re-download from BSE `AttachHis` on demand, and put `data/` on an
external drive or second partition before the backfill. Space plan (2026-09-20): personal photos (~70 GB) move to a new external SSD → C: ≈ 110 GB free, enough for everything. Postgres stays on C: (never on a removable drive); the PDF archive may live on the SSD.

**Family access without renting a server.** Cloudflare Tunnel from this PC → `dashboard.<domain>` with
Cloudflare Access (email one-time-code login, free ≤50 users); no router ports opened; needs a domain
(~₹800/yr) or a free subdomain. Alternative: Tailscale (free personal plan, but 3-user cap). Either way
the PC must be on. If uptime becomes a problem (month 3+): a ~₹400–500/month Indian VPS hosting only
Postgres + the web app, with this PC pushing NSE data; BSE collection can likely move to the VPS since BSE
has no confirmed cloud block.
