# Research findings — spec v1.0 vs. reality (2026-09-20)

Every claim below was either probed live from this machine (home IP, Windows 11) on
2026-09-19/20, or comes from official docs / maintained libraries. Tags:
**[live]** = fetched from here today · **[doc]** = official documentation ·
**[3p]** = third-party report · **[unverified]**.

## 1. Corporate filings (the core feed)

### BSE announcements API — works, and is the primary feed
- Endpoint: `api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w` with
  `strType=C&strSearch=P&strCat=-1&strPrevDate=YYYYMMDD&strToDate=YYYYMMDD&pageno=N`. [live]
- Needs a browser `User-Agent` **and** `Referer: https://www.bseindia.com/`. No UA → 301 soft-block; no Referer → 403. [live]
- Page size fixed at 50; `Table1[0].ROWCNT` = total. Sweeping all pages of a day is lossless (928/928 unique NEWSIDs). [live]
- `AnnGetData/w` (older endpoint) is dead ("No Record Found!"). [live]
- Response fields (28): `NEWSID` (GUID, dedupe key), `SCRIP_CD`, `SLONGNAME`, `HEADLINE`, `NEWSSUB`,
  `CATEGORYNAME`, `SUBCATNAME` (may be null), `ATTACHMENTNAME`, `Fld_Attachsize`, `DT_TM`, `NEWS_DT`,
  `DissemDT`, `CRITICALNEWS`, `PDFFLAG`, `MORE`, … [live]
- PDF URL: `www.bseindia.com/xml-data/corpfiling/AttachLive/<ATTACHMENTNAME>`; older filings move to
  `AttachHis/`. Try Live then His. ~1% of rows have no attachment. [live]
- **Backfill:** unfiltered (`strCat=-1`) queries only work **one day at a time**; multi-day windows return `{}`.
  Category-filtered windows work up to 31 days but are ~2.4% lossy (null-subcat "Others", the
  leading-space `Corp Action` variant). 12-month backfill = 365 per-day sweeps ≈ 15–20k requests; 20 back-to-back
  requests hit no rate limit. Data available back to at least 2023. [live]
- CDN `Cache-Control: max-age=60` → polling faster than 60 s buys nothing. [live]
- Blocking: Akamai (not Cloudflare). One 2025 report of 403 from Google Colab (overseas datacenter IP) while an Indian IP worked. [3p]

### Volume — measured
| Day | Filings (equity) |
|---|---|
| 2026-09-15 / 16 / 17 / 18 | 613 / 806 / 706 / 928 |
| Saturday 2026-09-19 | 456 |
| 2026-08-14 (results season) | 3,746 |
| 2025-11-14 (results season) | 4,255 |

The spec's "2000+/day" is a results-season figure. Design for bursts of ~4,500/day, median ~800.

### Timing — the spec's key claim is confirmed
| Day | In market hours (09:15–15:30) | Outside |
|---|---|---|
| 2026-09-17 | 30% | 70% |
| 2026-09-18 | 31% | 69% |
| 2026-08-14 | 28% | 72% |

Financial-result filings cluster 16:00–19:00. **Speed is irrelevant for ~70% of filings; next-day positioning is the product.**

### Category taxonomy (exact strings, for the stage-1 classifier)
Top-level `CATEGORYNAME`: `Company Update`, `AGM/EGM`, `Insider Trading / SAST`, `Others`, `Board Meeting`,
`Result`, `New Listing`, and three dirty variants `Corp. Action`, `Corp Action`, and `Corp Action` with a leading space. [live]

Price-relevant `SUBCATNAME`s observed (Company Update unless noted):
`Award of Order / Receipt of Order` (13–16/day), `Acquisition` (8–13/day), `Credit Rating` (12–21/day),
`Investor Presentation`, `Press Release / Media Release`, `Raising of Funds`, `Preferential Issue`,
`Qualified Institutional Placement`, `Open Offer`, `Scheme of Arrangement`, `Restructuring`,
`Memorandum of Understanding /Agreements`, `Diversification / Disinvestment`, `Change in Management`,
`Resignation of Director` / `Resignation of Chief Financial Officer (CFO)`, `Clarification`,
`Board Meeting / Outcome of Board Meeting` (17–21/day normal, 682 on a results day),
`Result / Financial Results` (4/day normal, 693 on a results day),
`Corp. Action / Dividend`, `Corp. Action / Record Date`, `Corp Action / Daily Buy Back of equity shares`.

Noise (drop): `AGM/EGM/*`, `Insider Trading / SAST / Closure of Trading Window`, `Newspaper Publication`,
`Allotment of ESOP / ESPS`, `Analyst / Investor Meet` (intimation only), `Reg. 34 (1) Annual Report`,
SAST Reg 29/31 disclosures, compliance certificates, `Others / null`.

No endpoint exposes the taxonomy; it must be learned from data and whitespace-normalised.

### Filing PDFs — text, not scans
12 of 12 sampled "Award of Order" PDFs were text-extractable with pdfplumber, 2–3 pages, 200 KB–7 MB. [live]
Revised disclosures appear as a **second row with a new NEWSID** (HEG filed twice on 18 Sep) → alert dedupe must
group by (scrip, subcategory, day), not by NEWSID alone.

### Company master — solves the mcap join
`api.bseindia.com/BseIndiaAPI/api/ListofScripData/w?segment=Equity&status=Active` returns 5,037 rows with
`SCRIP_CD`, `scrip_id`, `ISIN_NUMBER`, `GROUP`, `Mktcap` (₹ cr), `INDUSTRY`. [live]
Groups: B 1832, X 1126, A 699, XT 466, **M 386 / MT 143 (SME platform)**, T 234, Z 67.
Many order-win filers are SME (M/MT) or trade-to-trade (T/XT). These need a flag and a default exclusion from alerts.
`ComHeader/w?scripcode=` gives sector, index membership, PE. [live]

### NSE announcements — works as a second feed
- `www.nseindia.com/api/corporate-announcements?index=equities&from_date=&to_date=` → **12 months in one call**
  (181k rows, 128 MB, 35 s). `seq_id` is a monotonic cursor; `sm_isin` joins to BSE via ISIN; `attchmntFile` is an absolute PDF URL. [live]
- Today it answered with a Chrome UA alone, no cookies; the NSE homepage 403'd curl. Fingerprint-based, varies. Keep a cookie bootstrap with reset-on-error. [live]
- `api/corporate-board-meetings` (77 rows for the coming two weeks, includes purpose and XBRL link) and
  `api/corporates-corporateActions` (357 rows for Sep) work. [live]
- Different subject vocabulary (`desc`): "Bagging/Receiving of orders/contracts", "Awarding of order(s)/contract(s)", etc.

## 2. Market data

| Source | Status | Notes |
|---|---|---|
| NSE UDiFF bhavcopy `nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_YYYYMMDD_F_0000.csv.zip` | **[live] works** (205 KB) | 34 cols, ISO dates, has `ISIN`, **no VWAP, no delivery**. Format only since 2024-07-08; legacy `cm<DD><MON><YYYY>bhav.csv.zip` for earlier dates. |
| NSE `sec_bhavdata_full_DDMMYYYY.csv` | **[live] works** (397 KB) | `AVG_PRICE` (= VWAP), `DELIV_QTY`, `DELIV_PER`, `NO_OF_TRADES`. Headers have leading spaces, `-` for nulls. **This is the primary EOD equity source.** |
| NSE pre-open `api/market-data-pre-open?key=ALL` | **[live] works** (2.2 MB) | `iep`, `finalQuantity`, `pChange`. Session rules changed 2026-09-07 (matching 09:10–09:12); poll once at ~09:13. |
| NSE holiday master | [live] works | |
| NSE IPO `api/ipo-current-issue`, `all-upcoming-issues`, `ipo-detail` | [live] works | `ipo-detail` carries **Name of the Registrar**, lot size, price band. |
| NSE `api/quote-equity` (order-book totals) | **[live] 403** | Route moved to `api/NextApi/apiClient/GetQuoteApi`. Highest-risk live feature. |
| NSE `api/option-chain-indices` | **[live] 404** | Moved to `api/option-chain-v3?type=Indices&symbol=&expiry=`. |
| NSE `api/historical/bulk-deals` | **[live] 503** | Moved to `api/historicalOR/bulk-block-short-deals`. |
| AMFI `portal.amfiindia.com/spages/NAVAll.txt` | [live] works (1.5 MB, 18k lines) | **Format changed 2026-08-19** (Plan/Option columns inserted → 8 fields). Parse by header, not position. The old `amfiindia.com/spages/` URL now 302s. mfapi.in is stale since the change. |
| yfinance 1.7.0, `.NS` tickers | [live] works | 1m bars: last **7 days** only; 5m: last **60 days**; daily: unlimited, split-adjusted. Smallcap 1m works. Rate-limit (429) risk from cloud IPs. |

**Every NSE host (`www.nseindia.com/api/*` and `nsearchives`) timed out from datacenter IPs** in the agents' probes, while all worked from this home IP. Reports of blocks from AWS, GCP, Azure, DigitalOcean, PythonAnywhere, Colab. [3p, consistent]. BSE has no confirmed datacenter block (one Colab 403 report).

## 3. Alerts, IPO, LLM, hosting

### WhatsApp Cloud API → not worth it for a family tool
Per-message template billing (₹0.115 utility), every alert shape needs an approved template, 24-hour
service-window rules, a spare number never used on WhatsApp, card on file, Oct-2026 billing changes.
Cost is trivial (~₹140/month); the operational friction is not. [doc]
**Telegram Bot API**: free, no templates, family group + DMs, 1 msg/s per chat. [doc]

### IPO allotment — the spec's Gmail assumption does not hold for this family
- Your Gmail: **zero** threads matching ASBA / IPO / allotment / UPI mandate in 2 years. [live]
- UPI-ASBA (Zerodha/Groww): on non-allotment there is **no email**, only a UPI mandate release + bank SMS.
  On allotment: CDSL/NSDL credit email + bank debit SMS. Bank-ASBA (net banking) sometimes emails the unblock. [doc]
- Registrar portals: 4 of 7 majors use CAPTCHAs (MUFG hCaptcha, Bigshare, Cameo, Purva). KFintech, Maashitla, Skyline showed no captcha markers. [live]
- NSE `ipo-detail` gives the registrar name → deterministic deep-link routing. [live]
- Free IPO feeds: IPO Guru (300 req/day, registrar + dates + lot), ipoalerts.in (25 req/day). [doc]

### LLM extraction
- Claude structured outputs are GA: `client.messages.parse(..., output_format=PydanticModel)`. [doc]
- Haiku 4.5: $1 / $5 per MTok. Native PDF input ≈ 2,300 tokens/page; local text ≈ 700 tokens/page. [doc]
- Prompt-cache minimum on Haiku 4.5 is 4,096 tokens; shorter prefixes silently don't cache. [doc]
- With stage-1 filtering to ~50–150 filings/day and local text extraction, cost is ≈ **$0.5–1.5/day**. Sending all 900/day as PDFs would be ~$5/day. Batch API halves the backfill cost. [doc, computed]
- India is a supported billing country; USD card prepaid. [doc]

### Hosting
- Hetzner CX line (the "€5 VPS") was repriced in June 2026 and is currently flagged unavailable; cheapest orderable ≈ €12. No India region. NSE blocks datacenter IPs anyway. [doc/live page]
- Indian-region options: DigitalOcean BLR1 $4, AWS Lightsail Mumbai $3.50–5, Oracle Free Tier Mumbai (capacity-starved). **Whether NSE's Akamai rules pass these ranges is unverified.**
- This machine: Python 3.13 + uv, Node 21 (EOL; Next.js wants 20/22 LTS), git. **No Docker, no WSL, no Postgres, no Go.**

### SEBI
A private, unpaid, family-only tool with no clients and no public distribution is outside RA/IA scope
(RA Regs 2014 exclude internal communications and statistical summaries; IA Regs require "for consideration"). [doc, not legal advice]

## 4. Library landscape (PyPI, 2026-09-20)
`bse` 3.3.1 and `nse` 4.0.1 (BennyThadikaran) are the only maintained wrappers with announcements; both thin, with
known bugs (BseIndiaApi #13). Raw `httpx` with the parameters above is simpler.
`arch` 8.0.0 · `pdfplumber` 0.11.10 · `APScheduler` 3.11.3 (**4.x still alpha**) · `httpx` 0.28.1 · `FastAPI` 0.141.1 ·
`SQLAlchemy` 2.0.54 · `alembic` 1.20.0 · `polars` 1.44 (**pin <2**, 2.0rc out) · `yfinance` 1.7.0.

## 5. Where the spec is wrong or infeasible

| Spec says | Reality | Consequence |
|---|---|---|
| Deploy on a €5 Hetzner VPS | NSE blocks datacenter IPs; Hetzner CX gone | Collector must run on a residential Indian IP (this PC) or an Indian VPS to be tested first |
| WhatsApp Cloud API | Template/billing friction for 4 recipients | Telegram primary; WhatsApp v2 behind a notifier interface |
| Gmail ASBA parser is the "authoritative" allotment source | No ASBA mail in this account; UPI-ASBA sends no non-allotment email | Manual entry is the primary path; CDSL credit email = "allotted" signal only |
| Backfill 12 months, measure entry at t0+120 s and ret_15m | Free intraday data covers only 60 days (5m) / 7 days (1m) | 12-month measurement at daily granularity (next open / close / 1d / 5d / 20d); intraday capture only for the last 60 days and for everything caught live going forward |
| Order-book imbalance every 5 min on ~300 names | quote route moved, cookie-fingerprint churn, 403 from here today | Drop from v1; revisit with the NextApi route |
| bhavcopy gives VWAP | UDiFF has none | sec_bhavdata_full is the primary EOD file |
| BSE poller at 60 s | CDN max-age 60 s; 70% of filings are after hours | 60 s in-hours, 5 min after hours; no gain below 60 s |
| "2000+ filings/day" | 600–900 median, 3,700–4,300 peak | Size the backfill for per-day sweeps of up to 90 pages |
| order_to_revenue needs TTM revenue | No verified free source yet for smallcap TTM revenue | v1 materiality uses order_to_mcap + event weight; revenue ratio deferred until a source is verified |
| Go poller option | No Go on this machine; IO load is trivial | Python only |
