# Research — Quant section for the dashboard (2026-09-27)

Companion to `00-research-findings.md`, `01-plan.md` and `02-phases.md`. Nothing here is built yet.
It checks the five ideas already discussed (five-year backfill, risk view, block-bootstrap outlook,
rule replay, other methods) against this repo's code, this database and today's sources. It then says
what to build, in what order, and with which libraries.

Tags, as in `00`: **[live]** = fetched or queried from this machine today · **[doc]** = official
documentation · **[3p]** = third-party report · **[unverified]** = not checked. **[computed]** marks a
number worked out today from our own database with a light read-only query.

---

## 0. The answer in one table

| Idea | Verdict | The one thing that changes it |
|---|---|---|
| Five-year price backfill | **Build first** | `sec_bhavdata_full` has **the same 15 columns in Jan 2020 and Sep 2026** [live], so the existing `backfill_prices` can simply reach further back. Start at **2020-01-01** instead of five years back, so the March 2020 crash is in the data. Keep **every stock** in the file (about 0.7 GB more), not only 550: the download is the same either way, and the full set removes survivorship bias from the replay. |
| Drawdowns and recovery, per holding and portfolio | **Build** | Cheap, exact and easy to read. The portfolio line is a backcast of today's basket, because no buy dates are stored, and the page must say so. |
| Correlation and "effective number of bets" | **Build**, with the squared diversification ratio as the headline | On one year of data today: **60 stocks, spread across money like 18 equal ones, moving together like 3.6 independent ones** [computed]. |
| Block-bootstrap Monte Carlo | **Build**: no drift, stationary bootstrap, average block of 20 sessions, NIFTYBEES on the same paths | It shows how *wide* a year can be. It is not a forecast. Add named stress replays (Mar 2020, H1 2022, the late-2024 smallcap fall). |
| Replay of the decision ladder | **Build in two stages** | Only the price rules and the promoter rules (once dated by when they were known) can be replayed today. The accounts rules cannot: **the `fundamental` table holds one day (2026-09-22)** [live]. `trim` and `big_loss` cannot either: **none of the 77 lots has a buy date** [live]. |
| Beta vs Nifty, risk share per holding, market-mood badge | **Build** (small and explainable) | — |
| VaR / CVaR | **Build, but only as words inside the outlook** ("worst 5 of 100 simulated years") | No separate 1-day VaR tile. |
| Event study on filings | **Later** | Needs the BSE filings backfill from phase 4; `announcement` only starts on 2026-09-14 [live]. |
| Factor exposures (size/value/momentum) | **Later** | IIMA's free Indian factor library is only updated to **Dec 2025** [live]. |
| GARCH volatility | **Later** (already phase 6) | — |
| HMM regimes, Kelly sizing, portfolio optimisers | **Skip** | Each one is unexplainable, needs return forecasts, or outputs buy/sell weights. |

---

## 1. What we hold today (measured 2026-09-27)

| Fact | Value | Tag |
|---|---|---|
| `daily_bar` | 779,252 rows, 2025-09-16 → 2026-09-25, **254 sessions**, 3,390 symbols on the last day, 159 MB | [live] |
| Whole database | 310 MB | [live] |
| `bse_daily_bar` | 482,982 rows, 251 sessions | [live] |
| `holding` | **77 lots, 76 companies** (not ~60); **none of the 77 lots has a `buy_date`** | [live] |
| Holdings with no NSE symbol (BSE-only) | 5 | [live] |
| Holdings with fewer than 200 NSE sessions in the year | 7 recent listings, plus the 5 BSE-only | [live] |
| Holdings in today's Nifty 500 | 44 of 76 | [live] |
| `fundamental` | **one `as_of` (2026-09-22)**, 513 companies | [live] |
| `shareholding` | 70 companies, 128 distinct `as_of` values, 2015-12-31 → 2026-07-30 | [live] |
| `announcement` | 7,014 rows, **2026-09-14 → 2026-09-23 only** | [live] |
| `event_outcome` | 625 rows, reaction days 2026-09-15 → 2026-09-24 | [live] |
| `market_flow` | 4 days | [live] |
| `corporate_action` | ex-dates 2026-08-19 → 2026-10-28 | [live] |
| `index_member` | Nifty 50 / Next 50 / 100 / 200 / 500 (501) / Midcap150 / Smallcap250 / Total (755), **as of 2026-09-22 only** | [live] |
| NIFTYBEES in `daily_bar` | all 254 sessions | [live] |

What this data already says about the portfolio. Basis: one year, the 60 NSE holdings with at least 240
sessions (92% of the NSE-priced value), today's quantities [computed].

| Measure | Portfolio | NIFTYBEES |
|---|---|---|
| Annualised volatility | 18.8% | 12.3% |
| Beta to NIFTYBEES (R²) | 1.17 (0.59) | 1 |
| Worst peak-to-trough in the year (today's basket, backcast) | −11.1% | −13.8% |
| Average pairwise correlation (median) | 0.26 (0.25) | — |
| Share of daily movement in the first principal component | 28.5% | — |
| Money spread: 1 / Σw² | 18.3 "equal" stocks | — |
| Squared diversification ratio (DR²) | **3.6 independent bets** | — |
| Autocorrelation of \|daily return\| at lags 1 / 5 / 10 / 20 | 0.20 / 0.12 / 0.11 / −0.02 | 0.17 / 0.16 / 0.24 / 0.07 |
| Autocorrelation of daily return at lags 1 / 2 / 5 | — | 0.00 / 0.01 / −0.03 |

The last two rows are the case for a *block* bootstrap. Daily returns have no memory, but the size of a
day's move does: volatility clusters, and the effect fades after roughly 10–20 sessions.

---

## 2. Five-year (really six-and-a-half-year) price backfill

**What it shows the family:** "Charts, drawdowns and every risk number now cover the COVID crash,
the 2022 fall and the 2024–25 smallcap slide, not just the last twelve months."

### 2.1 The files, as they are today

| File | URL pattern | Available | Contents | Tag |
|---|---|---|---|---|
| Delivery / full bhavdata (**primary**) | `nsearchives.nseindia.com/products/content/sec_bhavdata_full_{DDMMYYYY}.csv` | Answers for 2020-01-01, 2020-06-01, 2021-01-04 (230 KB, 2,055 rows), 2024-07-03 and 2026-09-25 (3,507 rows). **2019-01-02 and 2016-04-01 return 404.** The archive starts somewhere in 2019. | Header **identical** in 2021 and 2026: `SYMBOL, SERIES, DATE1, PREV_CLOSE, OPEN_PRICE, HIGH_PRICE, LOW_PRICE, LAST_PRICE, CLOSE_PRICE, AVG_PRICE, TTL_TRD_QNTY, TURNOVER_LACS, NO_OF_TRADES, DELIV_QTY, DELIV_PER`. No ISIN. | [live] |
| Legacy CM bhavcopy (ISIN source before July 2024) | `nsearchives.nseindia.com/content/historical/EQUITIES/{YYYY}/{MON}/cm{DD}{MON}{YYYY}bhav.csv.zip` | Answers for 2021-01-04 (76 KB). **Last file 2024-07-05; 2024-07-08 returns 404.** | `SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN` | [live] |
| UDiFF CM bhavcopy (ISIN source from July 2024) | `nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{YYYYMMDD}_F_0000.csv.zip` | **First file 2024-07-08; 2021-01-04 returns 404.** | `TckrSymb`, `ISIN`, `SctySrs` … (already parsed by `parse_bhavcopy_isins`) | [live] |
| All-index daily close | `nsearchives.nseindia.com/content/indices/ind_close_all_{DDMMYYYY}.csv` | Answers for 2021-01-04 (88 rows, 8 KB) and 2026-09-25 (167 rows, 17 KB) | Index name, OHLC, and the index's **P/E, P/B and dividend yield**, per index per day. Nifty 50 closed at 23,140.5 on 2026-09-25; Nifty 500 at 11,691.8 on 2021-01-04. | [live] |
| Symbol changes | `nsearchives.nseindia.com/content/equities/symbolchange.csv` | Answers, 1,065 rows | `company, old, new, date`, e.g. `ETERNAL LIMITED,ZOMATO,ETERNAL,09-APR-2025`, `LTIMindtree Limited,LTI,LTIM,05-DEC-2022` | [live] |
| Name changes / equity list | `…/content/equities/namechange.csv`, `…/EQUITY_L.csv` | Both answer | — | [live] |
| BSE, before its UDiFF | `www.bseindia.com/download/BhavCopy/Equity/EQ_ISINCODE_{DDMMYY}.zip` | Answers for 2021-01-04 and 2024-07-05 | `SC_CODE, …, CLOSE, LAST, PREVCLOSE, …, ISIN_CODE, TRADING_DATE` | [live] |
| BSE UDiFF | `…/BhavCopy_BSE_CM_0_0_0_{YYYYMMDD}_F_0000.CSV` | Answers for 2024-07-05 and 2024-07-08; **2021-01-04 returns an HTML page** | already parsed by `collect/bse/eod.py` | [live]; exact BSE cut-over date [unverified] |

**The July 2024 UDiFF switch does not affect our primary file.** It only changes where the ISIN comes
from: the legacy `cm…bhav.csv.zip` up to 2024-07-05, UDiFF from 2024-07-08. `sec_bhavdata_full` kept its
format for the whole window, so `parse_delivery` works unchanged on 2020 files [live].

### 2.2 Weekend special sessions — a real gap in today's data

`jobs/backfill.plan_days` keeps only weekdays (`d.weekday() < 5`). NSE has held sessions on weekends,
and each one has a delivery file [live]:

| Date | Day | Occasion |
|---|---|---|
| 2020-11-14 | Sat | Muhurat |
| 2023-11-12 | Sun | Muhurat |
| 2024-01-20 | Sat | Special live session |
| 2024-03-02 | Sat | Disaster-recovery session |
| 2024-05-18 | Sat | Disaster-recovery session |
| 2025-02-01 | Sat | Union Budget |
| 2026-02-01 | Sun | Union Budget |

`daily_bar` has **no row for 2026-02-01**, and no weekend dates at all [live]. `Series` and the movers
SQL both chain `close / prev_close`, and Monday's `PREV_CLOSE` is Sunday's close. So **the whole Friday →
Sunday move of Budget day 2026 is missing from every return we show.** The fix is small and belongs in
step 1 of the build order:

- a `config/special_sessions.yaml` list (the seven above, plus any future ones from NSE circulars), added
  to the planned days;
- a data-doctor check that catches the next missing session automatically. On a day *t*, if for most
  symbols `prev_close(t) ≠ close(previous stored session)`, a session is missing between them. This needs
  no outside source and costs one query.

### 2.3 Symbol changes, ISIN changes, delistings

Today the backfill fills `isin` from the *current* `instrument` table, by symbol. Over six years that is
wrong in three ways:

1. **Renames.** Rows before 2025-04-09 say `ZOMATO`. `series_for(instrument)` asks for `ETERNAL` and gets
   only the history after the rename. Fix: load `symbolchange.csv` into a small `symbol_change(old, new,
   changed_on)` table, and have the series reader follow the chain backwards. It should use an old symbol
   only for dates before `changed_on`, so a ticker later reused by another company is not stitched in.
2. **ISIN changes** (face-value splits, as with TAAL Tech on 2026-09-22 — commit `43bf3d9`). The symbol
   stays and the ISIN moves. Take the ISIN from **that day's own file** (legacy bhavcopy or UDiFF) and
   store it on the row as filed. Returns are unaffected because they chain `close/prev_close`.
3. **Delisted and merged companies.** They simply stop appearing. Keep their rows: they are exactly the
   cases a replay must see (§6.2).

The existing split repair stays as it is (`adjusted_prev`, which snaps jumps beyond ±30% to 1.5/2/…/100).
Six years of data will contain more of those events, so the data doctor should report how many repairs
it applied and list any day it had to treat as flat.

### 2.4 Which stocks to keep — push-back on "Nifty 500 + holdings only"

Keeping ~550 companies saves disk, but **not downloads**: each day is one file with every stock in it,
fetched either way. What filtering throws away is the thing the replay needs most:

- Today's Nifty 500 is a list of **survivors and winners**. A 2021 small-cap that fell 80% and left the
  index is not in it. A replay on today's list never sees a rule firing before a fall like that.
- The index membership we hold is one snapshot (2026-09-22) [live]. No free, clean history of past
  constituents exists [unverified — NSE publishes press releases about changes, not a table].
- A **point-in-time universe** can be built from our own data instead. On each evaluation date, take
  "the 500 EQ-series stocks with the highest median 60-session turnover, with at least 250 sessions of
  history". That needs the full cross-section.

| Option | Rows (2020-01 → 2025-09, ≈1,430 sessions) | Disk at 204 B/row | Replay honesty |
|---|---|---|---|
| 550 companies | ≈0.8 M | ≈160 MB | Survivorship bias, which must be printed on every number |
| Every equity-series row (EQ/BE/BZ/SM/ST, as `parse_delivery` already filters) | ≈3.7 M (2,000 a day in 2020, rising to 3,400) | **≈0.75 GB** | A point-in-time universe is possible |

With 37 GB free, **the recommendation is the full cross-section**. If you still prefer 550, the replay can
run on it anyway, but every hit rate must carry the label "today's Nifty 500 only — companies that
dropped out are missing". One side effect to plan for: the Movers page's 5-year window would scan
≈4.5 M rows. Its result is already cached for 10 minutes, and a plain index on `daily_bar(date)` keeps the
scan bounded.

### 2.5 Rate, holidays, runtime

- **Rate limits:** NSE publishes none for `nsearchives` [unverified]. Today about 30 probes, 2–3 s apart,
  all answered in 0.1–0.6 s [live]. Keep the existing safety checks:
  - `MAX_EMPTY_STREAK = 3`: three "no file" weekdays in a row probably means a block, so stop;
  - `MAX_FAILS_IN_A_ROW = 4`;
  - the run is resumable and skips days already stored.

  Pause **8 s** between requests instead of 20 s. Each day needs three small files: the delivery file,
  the ISIN file and `ind_close_all`.
- **Holidays:** already handled correctly. A file only counts if the `DATE1` inside it is the day asked
  for, and confirmed closed days go to `data/eod/closed_days.txt`. The only new work is §2.2.
- **Runtime:** ≈1,430 sessions × 3 requests × 8 s ≈ 9.5 hours, ≈0.55 GB downloaded. Run it with
  `max_days=250` per night (≈1.7 h) for five or six nights, keeping the existing shape: one day per
  transaction, nothing held in memory between days. Back up the database after each night (the
  machine-health rule).
- **Files:** read in memory and discarded, per the "information, not documents" rule. Nothing is kept
  beyond the 7-day window.

**Data needed / suffices?** Yes. All of it is free and reachable from this IP today.

**Code:**
- `collect/nse/eod.py` (+ `fetch_legacy_bhavcopy`, `parse_legacy_isins`);
- `collect/nse/index_close.py` (new);
- `collect/nse/symbols.py` (new, reads `symbolchange.csv`);
- `collect/bse/eod.py` (+ an `EQ_ISINCODE` parser for the five BSE-only holdings);
- `jobs/backfill.py` (special sessions, ISIN per day, index closes).

**Tables:** `index_close(index_name, date, open, high, low, close, pe, pb, div_yield)` and
`symbol_change(old_symbol, new_symbol, changed_on, company)`.

**Tests:**
- parsers, on 3-row fixtures of each file shape (2021 legacy, 2024 UDiFF, 2026 delivery,
  `ind_close_all`, `symbolchange`);
- `plan_days` with special sessions;
- the missing-session doctor check, on a synthetic Friday → Monday with a stale `prev_close`.

**Pitfalls & honesty.** Returns are **price-only**: dividends are not added back. `ind_close_all` gives
the Nifty's dividend yield (1.22% on 2026-09-25 [live]), so the page can say "plus roughly 1–1.5% a year
in dividends, not shown". Before 2021 the file has ~2,000 rows a day against 3,400 now: the market grew,
the data did not shrink.

---

## 3. Risk view per holding and for the portfolio

**What it shows the family:** "How far each stock has fallen from a high before, how long it took to
come back, and how much of the portfolio's day-to-day swing each one is responsible for."

### 3.1 Drawdown and recovery

Method, on the split-safe `Series` values *P*:
- drawdown: `DD_t = P_t / max(P_s, s ≤ t) − 1`;
- worst drawdown = `min DD_t`;
- recovery = the first session after the trough where `P_t ≥` the earlier peak, or "not back yet,
  N sessions so far".

One pass over the series.

**Per holding:** worst drawdown since 2020, with peak, trough and recovery dates; the current drawdown;
the median time to recover from falls of 20% or more (if there were any).

**Per portfolio:** the same, on `V_t = Σ q_i · P_i,t` with **today's quantities**, i.e. "today's basket,
held all along". NIFTYBEES on the same dates is the yardstick.

Wording: *"Worst fall since 2020: −38%, Jan 2022 to Jun 2022. It took 14 months to get back."* ·
*"Today it is 12% below its high of the last six years."*

**Pitfalls.**
- The portfolio line is a backcast, and it flatters. The family did not hold this basket in 2020, and
  today's basket is partly what it is *because* those stocks did well.
- Without buy dates (none of the 77 lots has one) we cannot draw the family's real history.
- A stock listed in 2023 has a shorter record, so its "worst fall" is not comparable with one that lived
  through 2020. Show the span next to every number.

### 3.2 Beta to the market

Method: `β_i = cov(r_i, r_m) / var(r_m)`, on **weekly** log returns over up to three years (≈156 points),
with R².

Why weekly: stale prices bias the daily betas of thinly traded Indian small-caps towards zero (Dimson
1979, *J. Financial Economics* 7(2); the standard fix sums lagged betas) [unverified citation details].
Weekly returns are simpler and good enough.

- Benchmark: Nifty 500 from `index_close` (NIFTYBEES covers the Nifty 50 only).
- Hide beta when R² < 0.1 or there are fewer than 52 weeks.

Wording: *"When the Nifty 500 moves 1%, this stock has typically moved about 1.4% the same way (last three
years; a loose fit)."* The portfolio's beta of 1.17 today [computed] reads: *"The portfolio swings about a
sixth more than the market."*

### 3.3 Risk share (the natural partner of the `trim` rule)

Method: the Euler contribution `RC_i = w_i · (Σw)_i / (wᵀΣw)`. The shares sum to 100%.

Wording: *"5% of your money, 9% of the portfolio's swings."*

This answers the question `trim` asks ("how much rides on one company") with the stock's volatility and
correlations included, not only its weight. It stays an observation, not a new ladder rule, until the
replay (§6) has something to say about it.

**Data needed:** bars (have them) and index closes (step 2). **Compute:** milliseconds.

---

## 4. Do the holdings move together? Effective number of independent bets

**What it shows the family:** "Your 60 stocks move together like about 4 unrelated stocks would. Adding
more of the same kind barely changes that."

### 4.1 Four candidate measures, and why the second one leads

| Measure | Formula | Today [computed] | Uses money weights? | Uses correlation? | Explainable? |
|---|---|---|---|---|---|
| Money spread | `1 / Σ w_i²` | 18.3 | yes | no | "like 18 equal-sized stocks" |
| **Squared diversification ratio** | `DR = Σ w_i σ_i / √(wᵀΣw)`, bets = `DR²` | **3.6** | yes | yes | "like 3.6 unrelated stocks" |
| Eigenvalue participation ratio | `(Σλ)² / Σλ²` of the correlation matrix | 10.6 | no | yes | Hard to explain, and it ignores what you actually hold |
| Meucci's Effective Number of Bets | `exp(entropy)` of risk shares on principal components (Meucci 2009, *Risk* 22:74–79) | not computed | yes | yes | Hard to explain, and it depends on an arbitrary rotation |

**The recommendation is DR² as the headline.** Choueifaty & Coignard (2008) introduced the
diversification ratio. Choueifaty, Froidure & Reynier (2013, *J. Investment Strategies* 2(2):49–70) read
DR² as "the effective number of independent risk factors" [3p, via portfoliooptimizer.io and the SSRN
listing]. It is the only one of the four that depends on both what you hold and how it moves, and it has
a one-line explanation. Show money spread next to it, because the gap between 18 and 3.6 *is* the
message.

The honest part, worth printing: take equal weights, equal volatility and one common correlation ρ. Then
`DR² = N / (1 + (N−1)ρ)`, which can never exceed `1/ρ`. At our average ρ ≈ 0.26 the ceiling is about 4,
**however many stocks are added**. More Indian equities do not buy more diversification; different kinds
of assets would. That is a fact, not advice.

Caveats:
- DR² has no upper bound when correlations turn negative. That is not a practical issue for a long-only
  stock book [3p].
- With one year of data (T/N ≈ 254/60 ≈ 4) the correlation matrix is noisy, and noise inflates the
  eigenvalue measures. With 1,400+ sessions (T/N ≈ 23) it is fine without shrinkage.
- **Correlations rise in falls** (Longin & Solnik 2001, *J. Finance* 56(2)) [unverified citation details].
  So also compute DR² on the worst 10% of Nifty 500 days only, and show: *"On the market's bad days, it is
  like 2.1 unrelated stocks."*

### 4.2 Showing correlation without a 76×76 heatmap

A heatmap of 76 names is unreadable on a phone. Show two things instead:
- **Groups that move together.** Average-linkage clustering on the distance `1 − ρ` (scipy
  `cluster.hierarchy`), cut at ρ ≈ 0.5, listed as named groups with each group's share of the money.
- **Per holding:** "moves most with: X, Y, Z" (its three highest correlations).

**Code:** `portfolio/risk.py`, pure: drawdown, beta, risk share, DR², money spread, groups.

**Tests:**
- two identical series → DR² = 1;
- N independent, equal-volatility, equal-weight series (seeded) → DR² ≈ N within tolerance;
- risk shares sum to 1;
- the drawdown of `[100, 120, 90, 130]` is −25%, recovered on the 4th point.

---

## 5. The one-year outlook: block-bootstrap Monte Carlo

**What it shows the family:** "If the next year is a random mix of the last six, the portfolio (₹11.8
lakh today) ends between ₹A and ₹B in 90 of 100 simulated years. In the worst 5 of 100 it is below ₹C.
The Nifty fund over the same simulated years: …"

### 5.1 Method

1. **Matrix.** Daily split-safe simple returns `R[t, i]`: one row per session since 2020-01-01, one column
   per holding, plus NIFTYBEES and the Nifty 500. A holding that did not trade on a day gets 0.
2. **Resample whole days.** Every simulated day is a real day on which all the holdings and the index
   moved together, so the correlation between stocks is kept exactly as it was.
3. **Stationary bootstrap** (Politis & Romano 1994, *JASA* 89(428):1303–1313 [3p, verified listing]).
   Start at a random day. For each next day, with probability `p = 1/b` jump to a new random day;
   otherwise take the following day, wrapping at the end. Blocks have random, geometrically distributed
   lengths with mean `b`. That keeps volatility clustering, and unlike fixed blocks it gives a stationary
   series.
4. **Block length.** `arch.bootstrap.optimal_block_length` implements Politis & White (2004, *Econometric
   Reviews* 23(1):53–70) with the Patton, Politis & White (2009) correction. It returns `b_sb` for the
   stationary bootstrap [doc].
   - On raw returns it gives a short block, because returns have no memory (our lag-1 autocorrelation is
     0.00 [computed]).
   - On `|r|` it reflects volatility clustering. Our `|r|` autocorrelation fades between 10 and 20
     sessions [computed].

   **Use b = 20 sessions (about a month).** Put the Politis–White figure for `|r|` beside it in a
   developer note, and re-check with 10 and 40 once. If the 5th percentile moves by more than a couple of
   percent, say so on the page.
5. **Paths.** 10,000 paths × 250 sessions, buy-and-hold with today's quantities:
   `V_T = Σ_i V_i,0 · Π_t (1 + r_i,t)`. No rebalancing, no new money, no dividends. Also track each path's
   worst peak-to-trough, because "down 25% at some point in the year" is what people feel.
6. **Drift.** Bootstrapping 2020–2026 bakes that period's average return into the middle of the fan, and
   it was a strong bull run for mid- and small-caps. **Default: remove the drift.** Subtract each column's
   mean daily log return before sampling. The fan then shows *how wide* a year can be, centred on today's
   value. This avoids a forecast in disguise, and the "future price" wording SEBI dislikes (§9). Keep the
   with-drift numbers in the developer note only.
7. **Seed.** Fixed per `as_of` date, so the page does not change between reloads.

**Outputs stored** (facts, not paths):
- the `p05, p10, p25, p50, p75, p90, p95` percentiles of `V_T`;
- the mean of the worst 5% (expected shortfall, or CVaR);
- the median and 5th-percentile worst fall within the year;
- the same four numbers for NIFTYBEES on **the same sampled days**;
- monthly percentile points for a fan chart (12 × 5 numbers).

Monte Carlo error at 10,000 paths is negligible next to the model's own assumptions. The 5th
percentile's rank is uncertain by `√(0.05·0.95/10,000)`, about 0.2 percentage points of the distribution.

### 5.2 Stocks with short histories

12 of 76 holdings have less than a year of data: 7 recent NSE listings, and the 5 BSE-only holdings until
their BSE history is backfilled [live]. Options:

| Option | Keeps correlation with the market | Keeps the crash days | Verdict |
|---|---|---|---|
| Resample only the common window | yes | **no** — the window shrinks to the youngest stock's life | Reject |
| Drop the stock from the simulation | — | yes | Reject: it understates risk, silently |
| **Market-model fill**: before listing, `r_i,t = β_i · r_m,t + e`, with `e` drawn from the stock's own residuals | yes, through the market | yes | **Use** when the stock has at least 120 sessions of its own |
| Industry fill: that day's median return for its NSE industry, scaled to the stock's own volatility | yes, through the industry | yes | Use below 120 sessions (needs the full cross-section, §2.4) |

The page lists the filled holdings: *"3 holdings are too new to have lived through 2020–2022; their
past is estimated from the market."* Fill them once per run; do not store the synthetic returns.

### 5.3 Stress replays (named episodes, not random ones)

With history from 2020-01-01 we can also apply real episodes to today's basket:
- **Feb–Mar 2020**, the COVID crash (the Nifty 50 fell roughly 38% peak to trough [3p]);
- **Jan–Jun 2022**;
- **Sep 2024 → Mar 2025**, the smallcap slide [3p, dates approximate].

Wording: *"If Feb–Mar 2020 happened again to today's holdings: −₹4.1 lakh at the worst point, against
−₹3.6 lakh for the same money in the Nifty fund."* Holdings not listed at the time use the §5.2 fill and
are named. This is the most intuitive number in the section, and the cheapest to compute.

### 5.4 Pitfalls & honesty

- It assumes the next year resembles a shuffled 2020–2026. That window contains one crash and no 2008. The
  bad-case numbers mean "bad like the last six years", not "worst possible". Say so under the chart.
- Correlations and volatility are those of the window. A regime that never happened in it cannot appear.
- For illiquid and SME holdings, the simulated price is a closing price, not a price you could sell 10,000
  shares at.
- Never phrase outputs as a probability of profit. "In 5 of 100 simulated years" is a count of simulated
  outcomes, not a chance for the real year.

**Tools.** The sampler is about 20 lines of numpy and easier to test than a wrapper around
`arch.bootstrap.StationaryBootstrap`. That class resamples rows jointly and supports `seed=`, but it
generates resamples as long as the data, while we want 250-day paths of row indices [doc]. Use arch only
for `optimal_block_length`.

**Code:**
- `portfolio/simulate.py`, pure: `stationary_indices(n_days, n_paths, length, mean_block, rng)`,
  `simulate_values(R, values0, idx)`, `summarise(values)`;
- a weekly job in `jobs/`;
- table `outlook_run(as_of, horizon_sessions, paths, mean_block, window_from, window_to, value_now,
  p05 … p95, es05, worst_fall_p50, worst_fall_p05, bench_*, fan_json, holdings_hash, code_version)`;
- `GET /api/portfolio/outlook`.

**Tests:**
- the same seed gives the same result;
- the mean block length is ≈ `b` over many draws;
- every sampled row is an original row (joint resampling);
- zero-variance input gives a single value;
- on a synthetic series, zero-drift centring puts the median within 1% of today's value.

**Compute.** The indices are 10,000 × 250 int32 = 10 MB. Gather in chunks of 500 paths: 500 × 250 × 80
float32 = 40 MB per chunk, 20 chunks. That is a few seconds in total, with peak memory under 100 MB
[estimate]. Run it weekly (Sunday) and whenever the holdings change, with the holdings hash plus the last
bar date as the cache key. It does not need to run nightly.

---

## 6. Replaying the decision ladder

**What it shows the family:** "When this warning fired on stocks in the past, how often was the next
three months worse than the market — compared with how often that happens to any stock anyway."

### 6.1 What can be replayed today, and what cannot

| Rule(s) in `health.py` / `action.py` | Needs | Point-in-time today? | Replay |
|---|---|---|---|
| `below_long_avg`, `weak_both_avgs`, `vs_short_avg`, `above_long_avg` | bars | yes | **Stage 1** |
| `far_from_high`, `near_high` | bars | yes | **Stage 1** |
| `lags_index`, `beats_index` | bars + benchmark | yes | **Stage 1** |
| `choppy` | bars | yes | Stage 1, as information only: test "choppy stocks move more", not direction |
| `sme`, `illiquid` | today's flags | **no** — the flags are current values | Stage 1 through a point-in-time proxy: series SM/ST, or median 20-session turnover below a line |
| `promoters_selling`, `promoters_buying` | shareholding | **only if dated by when it was known** | Stage 1, knowable from `quarter_end + 21 days` (the LODR Reg. 31(1)(b) deadline [3p]). The stored `as_of` values (2026-07-07, 07-20, 07-30 …) are not quarter ends, so first pin down which NSE field they come from. |
| `big_loss`, `big_gain` | the family's buy price | **no** — none of the 77 lots has a date | Skip, or run "as if bought 6 months earlier" as a separate, clearly labelled study |
| `heavy_weight`, `very_heavy_weight` → `trim` | past portfolio weights | **no** | Not a prediction rule. Judge it with the §3.3 risk share and the §5 outlook instead. |
| `results_soon` → `watch_results` | past results dates | no (board meetings start Aug 2026) | Stage 2: test "prices move more on results days" (`\|r\|` on results day ÷ median `\|r\|`) once BSE `Result` filings are backfilled |
| `recent_filing`, deals | filing and deal history | no (filings start 2026-09-14) | Stage 2, after the phase-4 backfill |
| `loss_making`, `dear_vs_industry`, `dear_price`, `cheap_vs_industry`, `weak_returns`, `strong_returns` | EPS, P/E and ROE as known then | **no — one snapshot, 2026-09-22** | **Cannot be replayed.** The `fundamental` table accrues daily from now on, so these become testable in a year or two. **Never** fill the past with today's figures. |
| `review` (at least 2 kinds from at least 2 areas) | all of the above | partly | Stage 1 replays a **narrower** review: the price kinds plus "promoters selling". The page must say this is not the live rule. |

### 6.2 Point-in-time rules for the replay

- **Signal time.** A rule on day *t* sees bars up to and including *t*, because the end-of-day file lands
  in the evening. Outcomes start at the **close of t+1**, because the family reads the page and acts the
  next day. Never measure from the close of *t*.
- **`db.pit` does not work for backfilled data.** It filters on `ingested_at ≤ as_of`, and every
  backfilled row has `ingested_at` set to the night we fetched it (in 2026). A replay through today's
  `pit.bars` would see *nothing* before 2026-09. The replay needs "knowable at" rules per table:

  | Table | Knowable at |
  |---|---|
  | bars | the bar's date |
  | shareholding | `quarter_end + 21 days` |
  | filings | dissemination time (`DissemDT`, not `NEWS_DT`), with the reaction-day logic already in `score/moved.py` |
  | fundamentals | `as_of`, from now on only |

  Add these to `db/pit.py` as explicit functions, and keep `research/` reading only through it.
- **Universe.** On each evaluation date, use the point-in-time top-500-by-turnover set from §2.4. Delisted
  stocks stay in the forward window up to their last trade: their last close is their outcome, and they
  are not dropped.
- **Run the real code.** Call `health.check` and `action.decide` on `HoldingFacts` built as of each date,
  rather than re-implementing the thresholds in SQL. A replay of a copy only tests the copy.
- **Stamp every run** with the git commit and the thresholds, so any number on the page can be traced back
  to the exact rules that produced it.

### 6.3 What to score

- **Evaluation dates:** the last session of each month, about 72 months from Oct 2020 (the first month
  with 200 sessions of history). Monthly rather than daily, so overlapping windows do not turn one event
  into sixty.
- **Forward windows:** 20, 60 and 120 sessions (≈1, 3 and 6 months). The headline is 60.
- **Outcomes for a caution rule:**
  - "trailed the Nifty 500 by 5+ points over the window" (excess return);
  - separately, "fell 15%+ from the entry at some point in the window" (the fall people feel).
- **Base rate:** the same outcome for **all stocks in the universe on the same dates**. A hit rate on its
  own is meaningless: in a falling month nearly everything trails. `action.py` already notes that in a
  falling market 34 of 76 holdings tripped the old price rules.
- **Lift** = hit rate ÷ base rate. Also report the median excess return of flagged against unflagged
  stocks.
- **"Good" rules** (`near_high`, `beats_index`, `promoters_buying`) get the mirror-image outcome.

### 6.4 Presenting it honestly

- **A range on every rate.** Start with the Wilson score interval,
  `(p̂ + z²/2n ± z√(p̂(1−p̂)/n + z²/4n²)) / (1 + z²/n)` — five lines, no library. But flags cluster in time
  (a bad month flags hundreds of stocks at once), which makes the Wilson interval too narrow. So also
  compute a **month-clustered bootstrap** interval (resampling months, not stock-months) and show the
  wider of the two.
- **No-skill comparison.** Shuffle the flags among stocks *within each month*, keeping each month's count,
  1,000 times. If the real lift is not above the 95th percentile of the shuffled lifts, print *"no better
  than picking the same number of stocks at random each month"*. This is the single most honest line on
  the page.
- **Small samples.** Below 30 flags or 12 distinct months, show the count and "not enough cases".
- **Holdout.** The thresholds in `health.py` are "judgement for now, to be checked against history". If
  they change after looking at the replay, the evidence shown must come from a period they were not tuned
  on: tune on 2020-10 → 2023-12, report on 2024-01 → 2026-08. Store both.
- **Many tests.** Several rules × three windows × two outcomes is a dozen tests. With that many, one
  "significant" result is expected by chance, so say so rather than highlighting the best one.
- **Wording:** *"Past record of this warning, 2024–2026: in 3-month windows after it fired, the stock
  trailed the Nifty 500 by 5+ points 44% of the time (range 39–49%). For all stocks: 37%. Not a
  forecast."* (Numbers illustrative.)

**Code:**
- `research/replay.py` (exists, empty) builds the as-of facts and calls the real rules;
- `measure/track_record.py` (exists, empty) turns flags and outcomes into rates, intervals and shuffles
  (pure);
- tables `replay_run(id, started_at, code_version, thresholds_json, universe, period_from, period_to)` and
  `rule_record(run_id, rule_code, window, outcome, period, n_flags, n_months, hits, base_rate, lift,
  ci_lo, ci_hi, shuffle_p95_lift, median_excess)`;
- `GET /api/research/rules`;
- a "Track record" section on the Portfolio page next to each label, and a `/research` page with the full
  table.

**Tests:**
- a **look-ahead canary**: a fixture where a bar dated *t+1* would flip a rule; the replay at *t* must not
  flip;
- the Wilson interval against known values (8/10 → 0.49–0.94);
- the shuffle keeps each month's count;
- a survivorship fixture: a stock that delists inside the window keeps its last close as its outcome.

**Compute.** About 72 dates × ~500 stocks ≈ 36,000 `check()` calls on price-only facts, each well under a
millisecond, so under a minute in total. Outcomes are one indexed pass over the bars. Build each date's
facts from one query per date (all stocks, trailing 260 sessions), not one query per stock. Run it on
demand after a rules change, not nightly.

---

## 7. Other methods: include, later, or skip

| Method | What the family would read | Data | Verdict | Reason |
|---|---|---|---|---|
| **Market-mood badge**: the Nifty 500's 20-session realised volatility as a percentile of its 2020–2026 history, plus its distance from its high | "Market mood: stormy — daily swings bigger than on 85% of days since 2020." | `index_close` | **Include** | Two numbers and no model; useful context for every other number on the page |
| **Beta** | §3.2 | bars + index | **Include** | Cheap and well understood |
| **Risk share** | §3.3 | bars | **Include** | Gives `trim` a risk-based companion |
| **VaR / CVaR** | Only inside §5: "worst 5 of 100 simulated years" and "the average of those" | outlook | **Include, as words** | A standalone "1-day 95% VaR" tile means nothing to the family and invites daily watching |
| **Stress replays** | §5.3 | bars since 2020 | **Include** | The most intuitive risk number there is |
| **Event study on filings** (which filing types move prices) | "After order wins above 10% of market cap, the median stock beat the market by 2.1% over 5 days (n = 84, range …)." | BSE filings backfill (phase 4; ~15–20k requests a year, per-day sweeps [live, doc 00]) | **Later** (it *is* phase 4) | Today there are 7,014 filings over 10 days; method below the table |
| **GARCH σ** ("this move is 2.8σ") | as in phase 6 | bars | **Later** | Already planned with arch; needs the long history first |
| **Factor exposures** (size / value / momentum) | "Your portfolio leans small-cap and momentum." | IIMA Fama–French–momentum library for India: free daily CSVs, **updated to Dec 2025**, no licence stated on the page [live] | **Later** | A 9-month lag, and `cap_bucket` plus sector already say most of this in plain words |
| **HMM regimes** (hmmlearn) | "The model thinks we are in regime 2." | index | **Skip** | Label switching, unstable fits, not explainable. hmmlearn is in "limited-maintenance mode"; its last release was 0.3.3 on 2024-10-31 [live]. The volatility percentile does the useful part. |
| **Fractional Kelly sizing** | "Put 7% in this stock." | expected returns | **Skip** | Needs a forecast of returns we do not have. The output is a position size, i.e. advice, and it is very sensitive to input error. |
| **Mean-variance / risk-parity optimisation** (riskfolio-lib, PyPortfolioOpt, skfolio) | "Target weights: …" | covariances + expected returns | **Skip** | Produces buy/sell weights (out of scope in `01-plan §7`), magnifies errors in estimated inputs, and brings heavy dependencies (cvxpy) |
| **Strategy backtesting frameworks** (vectorbt, backtesting.py, bt) | — | — | **Skip** | We replay *rules about holdings*, not a trading strategy. See §8 for licences and weight. |
| **1-day historical VaR, Sharpe/Sortino tiles** | "Sharpe 0.84" | — | **Skip** | Numbers without a sentence the family would act on. The Sharpe ratio of a backcast basket is especially misleading. |
| **Change-point detection** (ruptures) | — | — | **Skip** | `requires-python <3.14` [live], and nothing here needs it |

**Event study method, for when the data exists:**
- Market-adjusted abnormal return `AR = r_i − r_Nifty500`. Brown & Warner (1985) found simple adjustments
  adequate for daily data [unverified citation details]; see also MacKinlay (1997, *J. Econ. Literature*
  35(1)) [unverified].
- Cumulative abnormal return over [0,+1], [0,+5] and [0,+20], plus a **pre-event** [−5,−1] window to show
  leakage.
- Results-season events cluster on the same days, so use a date-clustered bootstrap or the Kolari &
  Pynnönen adjustment (2010, *RFS* 23(11):3996–4025 [3p, verified]).
- `event_outcome` already stores the raw inputs.

---

## 8. Libraries

Checked on PyPI today [live]:

| Package | Latest | Released | Licence | Py 3.13 on Windows | Weight / what it pulls | Use here |
|---|---|---|---|---|---|---|
| numpy | 2.5.3 | 2026-09-06 | BSD-3 (+ bundled 0BSD/MIT/Zlib) | cp313 wheels | nothing | **Yes.** Already installed transitively; declare it as a direct dependency. |
| scipy | 1.18.1 | 2026-08-21 | BSD-3 | cp313 wheels | numpy | **Yes** (arrives with arch): `cluster.hierarchy` for the groups |
| arch | 8.0.0 | 2025-10-21 | NCSA (permissive) | cp313 wheels | numpy, pandas, scipy, statsmodels | **Yes:** `optimal_block_length` now, GARCH in phase 6. Already in `uv.lock` under the `quant` extra, but **not installed in `.venv`** [live]. |
| statsmodels | 0.15.0 | 2026-08-27 | BSD-3 | cp313 wheels | patsy, formulaic | Comes with arch; not called directly |
| polars | 1.44.2 | 2026-09-09 | MIT | pure + runtime | — | **Yes** (already used): bulk reads and rolling windows for the replay |
| quantstats | 0.0.85 | 2026-09-26 | Apache-2.0 | pure | matplotlib, seaborn, **yfinance**, tabulate | No. It makes HTML/matplotlib tear sheets, not our UI, and every metric we need is a few lines. |
| empyrical-reloaded | 0.5.12 | 2025-06-01 | Apache-2.0 | pure | pandas, bottleneck | No. A pandas-series API with nothing we cannot write and test in 10 lines. |
| empyrical | 0.5.5 | 2020-10-13 | Apache-2.0 | — | — | No: abandoned |
| pyfolio-reloaded | 0.9.9 | 2025-06-02 | Apache-2.0 | pure | **`pandas<3.0`**, which conflicts with our pandas 3.0.6 | No |
| riskfolio-lib | 7.3.0 | 2026-05-31 | BSD-3 | cp313 wheels | cvxpy, clarabel, SCS, scikit-learn, statsmodels, arch, matplotlib, networkx, xlsxwriter | No: an optimiser |
| PyPortfolioOpt | 1.6.0 | 2026-02-26 | MIT | pure | cvxpy, scikit-learn | No: an optimiser |
| skfolio | 1.4.1 | 2026-09-26 | BSD-3 | pure | cvxpy-base, scikit-learn, plotly | No: an optimiser |
| vectorbt | 1.1.1 | 2026-09-26 | **Apache-2.0 with Commons Clause** (fair-code) [live] | pure, needs numba | numba, pandas ≥ 3.0.3, plotly, ipywidgets, … | No. Heavy and memory-hungry by design (it broadcasts everything), and built for a different problem. |
| backtesting (backtesting.py) | 0.6.6 | 2026-07-22 | **AGPL-3.0** | pure | bokeh | No: single-instrument strategies, and AGPL |
| bt | 1.2.3 | 2026-09-12 | MIT | cp313 wheels | ffn → matplotlib, scikit-learn, yfinance | No: an allocation-strategy framework |
| hmmlearn | 0.3.3 | 2024-10-31 | BSD | cp313 wheels | scikit-learn | No: "limited-maintenance mode" [live] |

**The smallest set: numpy + arch (with the scipy and statsmodels it brings), plus polars, which is already
here.** Everything else in this document — drawdown, beta, DR², risk share, the Wilson interval, the
stationary sampler, the shuffle test — is a small pure function with a unit test. That fits `health.py`'s
"fixed rules, same facts, same answer" style better than any framework. The `quant` extra already exists;
step 5 turns it on with `uv sync --extra quant` (or moves numpy into the main dependencies).

---

## 9. SEBI and wording

- Private, unpaid, family-only use behind the family password remains outside RA/IA scope (`00 §3`) [doc,
  not legal advice]. What would change that is **publishing** hit rates or outlooks.
- SEBI's PaRRVA framework (circular of 2025-04-04) lets registered advisers and research analysts cite
  past risk-return metrics **only when the agency has verified them** [3p/doc listing].
- SEBI's circular of 2025-01-29 bars unregistered persons from performance claims and from implying future
  prices [3p].
- Neither applies to a private family page. Both are reasons why the rule track record must never leave
  the login, must not be screenshotted into a group, and must never be phrased as a claim.
- Words to avoid on the page: *probability, chance of profit, expected return, target, will, forecast,
  signal, buy, sell*. Words to use: *in N of 100 simulated years, past record, trailed / beat the market,
  range, not a forecast*. The zero-drift default in §5 is partly for this reason: the outlook describes
  width, not direction.
- Every hit rate appears next to its base rate and its range, never as a bare percentage.

---

## 10. Where it all goes (layers, tables, endpoints, pages)

The layer contract (`api|cli → jobs → read → brief|measure|research|ipo|portfolio|notify → score →
extract → classify → normalise → collect → db → core`) fits without change:

| Layer | New or changed module | Pure? |
|---|---|---|
| `collect/nse` | `eod.py` (+ legacy bhavcopy ISINs), `index_close.py`, `symbols.py` | parsers pure |
| `collect/bse` | `eod.py` (+ `EQ_ISINCODE` parser) | parser pure |
| `db` | Models plus a migration for `index_close`, `symbol_change`, `holding_risk`, `portfolio_risk`, `outlook_run`, `replay_run`, `rule_record`. `pit.py` gains "knowable at" readers. | — |
| `portfolio` | `risk.py` (drawdown, beta, risk share, DR², groups), `simulate.py` (sampler, paths, summary) | **yes**, numpy only |
| `measure` | `track_record.py` (rates, Wilson, clustered bootstrap, shuffle) | **yes** |
| `research` | `replay.py` (as-of facts → the real `health.check` / `action.decide`); later `event_study.py` | reads via `db.pit` only |
| `read` | `risk.py` (assembles the data for the API) | — |
| `jobs` | `backfill.py` (special sessions, ISIN per day, index closes), `quant.py` (weekly risk and outlook; on-demand replay) | — |
| `api/routers` | `GET /api/portfolio/risk`, `GET /api/portfolio/outlook`, `GET /api/research/rules`, `GET /api/market/mood`, and a risk block inside `GET /api/stock/{symbol}` | — |
| `web` | Portfolio page: new "Risk" and "Outlook" sections; a `/research` page | — |

Components are all hand-drawn SVG in the style of `PriceChart.tsx` (single accent line, 10% wash, hairline
grid, crosshair tooltip, labels never colour alone):
- `DrawdownChart.tsx` — an "underwater" area below a zero line, with the deepest point labelled with its
  dates;
- `FanChart.tsx` — today's value, the 5–95 and 25–75 bands, the median line, and the NIFTYBEES median as a
  dashed overlay;
- `TogetherGroups.tsx` — named groups with their share of the money, not a heatmap;
- `RuleRecord.tsx` — one row per rule: the hit rate with a range bar, a tick for the base rate, and
  "n flags / months";
- `MoodBadge.tsx` — calm / normal / stormy, on Home.

**Tables store facts only:** summaries and percentiles, never simulated paths or intermediate matrices.

---

## 11. Compute budget on this laptop

| Job | When | Time | Peak memory | Notes |
|---|---|---|---|---|
| History backfill | 5–6 nights, `max_days=250` | ≈1.7 h a night, limited by the network | one day's file (<1 MB) | Back up after each night |
| Risk metrics (§3–4) | weekly, and when the holdings change | < 1 s | ~10 MB (80 × 1,700 floats) | Could even run on request |
| Outlook (§5) | weekly, and when the holdings change | a few seconds | < 100 MB, in chunks | Fixed seed per `as_of` |
| Stress replays | with the outlook | < 1 s | trivial | |
| Rule replay (§6) | on demand, after a rules change | < 1 min for stage 1 | one date's 500 × 260 window at a time | Never alongside the backfill |
| Event study | later, after phase 4 | minutes | per-event windows | |

Everything is single-threaded, one job at a time, with no parallel pools, in line with the machine-health
rule. Nothing here needs a GPU.

---

## 12. Things found in the existing code along the way

1. **Weekend sessions are never fetched** (`plan_days` keeps weekdays only). 2026-02-01 is missing, and its
   move is lost from every chained return (§2.2).
2. **`db.pit` will hide every backfilled row** from any as-of query, because it filters on `ingested_at`
   (§6.2).
3. **Backfilled rows get their ISIN from today's symbol map**, which is wrong across renames and ISIN
   changes (§2.3).
4. **No lot has a buy date.** That blocks the family's real history, XIRR, and any replay of `big_loss` or
   `trim`.
5. **Fundamentals cover a single day**, so the accounts rules have no history yet. Keep collecting daily.
6. **The stored shareholding `as_of` values are not all quarter ends.** Confirm what the NSE field means
   before using it point-in-time.

---

## 13. Recommended build order (each step ships on its own)

1. **Special sessions and the missing-session check.** Add `special_sessions.yaml`, make `plan_days`
   include those days, add the doctor check on `prev_close` continuity, and re-fetch 2026-02-01.
   *Ships:* returns across Budget day are right.
2. **Index closes and symbol changes, collected daily.** `ind_close_all` → `index_close`;
   `symbolchange.csv` → `symbol_change`. *Ships:* the Nifty 500 as a proper benchmark, and the market-mood
   badge on Home.
3. **History backfill to 2020-01-01.** For each day: the delivery file, that day's ISIN file and the index
   close. Use the full cross-section (or 550 if you decide so), and BSE `EQ_ISINCODE` files for the five
   BSE-only holdings. Resumable, in nightly batches. *Ships:* 1y/3y/5y charts and Movers windows that
   actually have data.
4. **Lineage-aware series.** `series_for` follows `symbol_change`, and the doctor reports split repairs
   over the whole history. *Ships:* full charts for renamed companies such as Eternal (formerly Zomato).
5. **Per-holding risk** (`portfolio/risk.py`): drawdown and recovery, beta, risk share;
   `/api/portfolio/risk`; `DrawdownChart`. Turn on the `quant` extra here. *Ships:* the Risk section.
6. **How the holdings move together:** DR², money spread, DR² on bad days, and groups. *Ships:* "like 4
   unrelated stocks".
7. **Outlook:** stationary bootstrap, no drift, NIFTYBEES on the same paths, the short-history fill, a
   weekly job, and `FanChart`. *Ships:* the one-year range.
8. **Stress replays** on today's basket. *Ships:* "if March 2020 happened again".
9. **"Knowable at" readers in `db.pit`, and the point-in-time universe.** *Ships:* nothing visible, but it
   unblocks step 10.
10. **Rule replay, stage 1:** the price rules, the dated promoter rule and the narrower review, with base
    rates, ranges, the shuffle test and the 2024–26 holdout. *Ships:* a track record beside each label.
11. **Collect what later stages need:** buy dates on lots (a form field), dates when shareholding became
    known, and daily fundamentals (already running). *Ships:* real P&L history as the dates are filled in.
12. **Later:** the phase-4 filing backfill, then the event study and stage 2 of the rule replay (results,
    filings); GARCH (phase 6); factor exposures if the IIMA data catches up.

---

## 14. Libraries chosen

| Library | Version (today) | Licence | Why |
|---|---|---|---|
| numpy | 2.5.3 | BSD-3-Clause | all the maths in §3–6 |
| arch | 8.0.0 | NCSA | Politis–White block length now, GARCH later; already in the lock |
| scipy | 1.18.1 | BSD-3-Clause | hierarchical clustering for the groups (comes with arch) |
| statsmodels | 0.15.0 | BSD-3-Clause | only as a dependency of arch |
| polars | 1.44.2 (pinned `<2`) | MIT | already used: bulk reads and rolling windows |

Nothing is added on the frontend: charts stay hand-drawn SVG.

---

## 15. Open questions for you

1. **Full cross-section (~0.75 GB) or 550 companies (~0.16 GB)?** The recommendation is the full set, for
   an honest replay.
2. **Start at 2020-01-01** (to include the COVID crash) rather than exactly five years back?
3. **Buy dates:** can the family's lots be dated, even roughly (month and year)? That unlocks real
   history, XIRR and the loss rules.
4. **Outlook centring:** no drift (width only, recommended), or the past six years' average return?
5. Should the outlook include mutual funds, FDs and cash, or stay equities-only for now?
6. **Who sees the rule track record:** everyone, or only you until it has a year of holdout behind it?
7. If the replay says a rule is no better than random, **remove it, or keep it as an observation without a
   label?**
8. Per-owner views (the Papa / Utsav tags) for risk and the outlook, or the whole family book only?

---

## Sources

- NSE archives, probed live today:
  - `sec_bhavdata_full_{DDMMYYYY}.csv` (2020-01-01 … 2026-09-25; 404 for 2019-01-02);
  - `cm{DD}{MON}{YYYY}bhav.csv.zip` (last file 2024-07-05);
  - UDiFF `BhavCopy_NSE_CM_…` (first file 2024-07-08);
  - `ind_close_all_{DDMMYYYY}.csv`, `symbolchange.csv`, `namechange.csv`, `EQUITY_L.csv`;
  - weekend session files for 2020-11-14, 2023-11-12, 2024-01-20, 2024-03-02, 2024-05-18, 2025-02-01 and
    2026-02-01.
- BSE `EQ_ISINCODE_{DDMMYY}.zip` and UDiFF, probed live today.
- The PyPI JSON API for every package in §8 (versions, dates, licences, wheels, dependencies), 2026-09-27.
- arch docs: [optimal_block_length](https://arch.readthedocs.io/en/latest/bootstrap/generated/arch.bootstrap.optimal_block_length.html),
  [StationaryBootstrap](https://arch.readthedocs.io/en/latest/bootstrap/generated/arch.bootstrap.StationaryBootstrap.html).
- Politis & Romano (1994), [The Stationary Bootstrap, JASA 89(428):1303–1313](https://www.tandfonline.com/doi/abs/10.1080/01621459.1994.10476870).
- Politis & White (2004), *Econometric Reviews* 23(1):53–70, and the Patton, Politis & White (2009)
  correction, 28(4):372–375 (as cited by the arch docs).
- Choueifaty, Froidure & Reynier (2013), [Properties of the Most Diversified Portfolio](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1895459);
  [discussion of DR² and its caveats](https://portfoliooptimizer.io/blog/the-diversification-ratio-measuring-portfolio-diversification/).
- Meucci (2009), [Managing Diversification](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1358533), *Risk* 22:74–79.
- Kolari & Pynnönen (2010), [Event Study Testing with Cross-sectional Correlation of Abnormal Returns, RFS 23(11):3996–4025](https://academic.oup.com/rfs/article-abstract/23/11/3996/1605665).
- [IIMA Fama–French and Momentum Factors for India](https://faculty.iima.ac.in/~iffm/Indian-Fama-French-Momentum/) (updated to Dec 2025).
- [hmmlearn README](https://github.com/hmmlearn/hmmlearn) ("limited-maintenance mode");
  [vectorbt on PyPI](https://pypi.org/project/vectorbt/) (Commons Clause).
- SEBI, [PaRRVA operationalisation circular, Apr 2025](https://www.sebi.gov.in/legal/circulars/apr-2025/recognition-and-operationalization-of-past-risk-and-return-verification-agency-parrva-_93321.html);
  [reporting on the finfluencer / education circular, Jan 2025](https://www.business-standard.com/markets/news/sebi-finfluencer-circular-live-stock-data-market-education-rules-125013000571_1.html).
- LODR Reg. 31(1)(b), the 21-day shareholding deadline: [TaxGuru summary](https://taxguru.in/sebi/sebi-quarterly-compliances-listed-companies-lodr-regulations.html).
- Cited from memory, not checked today, and tagged [unverified] above: Dimson (1979); Longin & Solnik (2001);
  Brown & Warner (1985); MacKinlay (1997); Choueifaty & Coignard (2008); the exact peak-to-trough falls of
  2020 and 2024–25.
