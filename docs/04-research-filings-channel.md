# Research — Filings channel: reels and cards from the dashboard (2026-09-27)

Companion to `00-research-findings.md` and `01-plan.md`. This is research only; nothing here is built.
The channel lives in a **separate private repo** (working name `market-reels`) that reads this
dashboard's HTTP API. The dashboard itself does not change except for the few read endpoints listed
in §1.6.

Tags, as in doc 00: **[live]** = fetched or queried from here today · **[doc]** = official
documentation (found, not always opened in full) · **[3p]** = third-party report · **[unverified]** =
could not confirm; treat as a question, not a fact. Database figures are **[live]** read-only queries
against the local Postgres on 2026-09-27. Nothing below is legal advice.

## 0. The answer in fifteen lines

1. **Content that works today is narrow**: order wins (the only event type with a trusted amount),
   block/bulk deals with named counterparties, and FII/DII flows. Results, acquisitions, fund raises
   and ratings need phase 5 / an LLM key before they carry numbers on screen.
2. **Angle**: "what companies told the exchange, sized against the company". The ratio-to-market-cap is
   the one thing other channels do not show, and it is arithmetic, not opinion.
3. **Cadence**: 1–2 reels on weekdays (0 on thin days, never padded), a Sunday recap reel, and one
   automatic evening card. The data supports 0–4 material mainboard filings a weekday and none at weekends.
4. **Render**: Remotion (free for an individual, bundles its own FFmpeg) on CPU, one render at a time,
   concurrency 2. Covers and cards come from the same components via `remotion still`.
5. **Voice**: Kokoro-82M (Apache-2.0, local) in a Python 3.12 venv; no Indian-English voice exists, so
   a pronunciation lexicon for crore/lakh/company names is part of step 1. The user's own voice is the upgrade path.
6. **Captions**: word timings from the TTS itself if available, else faster-whisper small int8 on the 30 s clip.
7. **Accuracy**: scripts never contain digits. Every number is a placeholder filled from `facts.json`,
   and QA re-finds each number in the filing PDF text before anything is posted.
8. **Posting**: Telegram automatic (free Bot API). Instagram and YouTube manual for the first 30 days,
   then Instagram via the Graph API (own account, Standard Access, no App Review). YouTube API uploads
   stay private until Google audits the project, so YouTube stays manual. **X has no free API tier any more**; post cards to X by hand or skip it.
9. **SEBI**: facts-only is defensible, but the line is "opinion providing a basis for an investment
   decision". So no tiers, no "worth a look", no precedent returns, no causes for price moves in public content.
   The 30-day price-data lag (SEBI circular of 8 May 2026, replacing the Jan 2025 three-month rule) matters only if a
   regulated entity ever pays or refers the channel. PFUTP Reg. 4(2)(k) makes a careless wrong number a legal matter, not just an embarrassment.
10. **Exchange terms**: both BSE and NSE sites forbid redistribution without written permission. Quote a few
    numbers per post with attribution; never republish feeds, tables or PDFs.
11. **Money**: YouTube Shorts ad revenue needs 10M Shorts views in 90 days (20M for new applicants from
    1 Feb 2027) and pays roughly ₹5–30 per 1,000 views in India [3p]. Treat it as a portfolio project
    that might grow an audience, not as income.
12. **Stop rule**: at day 90, continue only if median views per reel over the last 30 days are ≥ 1,000 on
    either platform **or** have tripled versus the first 30 days, and daily effort is ≤ 30 minutes, with zero wrong numbers posted.

---

## 1. What our data can support today

Read this section first. It sets what the channel can honestly say in October 2026, before any tooling.

### 1.1 Freshness: filings are stale since 2026-09-23 [live]

| Table | Latest row |
|---|---|
| `announcement` (BSE filings) | filed_on **2026-09-23** (7,014 rows from 2026-09-14) |
| `daily_bar` (NSE prices) | 2026-09-25 |
| `bulk_block_deal` | 2026-09-25 (514 rows) |
| `market_flow` (FII/DII) | 2026-09-25, **but 2026-09-24 is missing** (22, 23, 25 present) |

The filing sweeper has not written since Wednesday 23 September, while prices and deals landed on
Thursday and Friday. The collectors are probably not running continuously on this PC. **Gate:** the reel
pipeline must call `/api/status` first and refuse to build anything if the filings for the target day
are incomplete (the `reconcile` job already records `bse_rowcnt` against our count per day). A channel
that posts "today's filings" from a day with half its filings missing is worse than no post.

### 1.2 What carries a trustworthy number [live]

Stage-1 passes, last 30 days, originals only (revisions excluded):

| Event type | Count | Share with a size (`order_to_mcap`) |
|---|---|---|
| BOARD_OUTCOME | 217 | 0% |
| PRESS_RELEASE | 202 | 0% |
| CREDIT_RATING | 109 | 0% (never sized by design) |
| **ORDER_WIN** | **91** | **85%** |
| ACQUISITION | 72 | 0% |
| CLARIFICATION | 72 | 0% |
| FUND_RAISE | 45 | 0% |
| INSOLVENCY | 29 | 0% |
| RESULT | 25 | 0% (no results extraction until phase 5) |
| RESTRUCTURE / AGREEMENT / DIVIDEND / OPEN_OFFER / KMP_EXIT / OPERATIONS | 22 / 18 / 17 / 17 / 17 / 4 | 0% |

- **Only ORDER_WIN has a trusted amount.** That is deliberate (phase 2 rule: regex amounts size the
  ratio only for order wins).
- **`summary`, `counterparty` and `rating_action` are empty on every row**, because they come from the LLM
  step and `LLM_API_KEY` is unset. The counterparty in the DBL example below comes from the headline, not an extracted field.
- **Other types carry a regex amount that is often not the event value.** Example: Maithan Alloys'
  "acquisition" (22 Sep) shows ₹520 cr. The evidence sentence reads "Networth Rs. 520 Crore", which is the
  **target's net worth**, not the price paid. Axiscades' ₹0.15 cr is the authorised capital of a new subsidiary.
  Rule: for any type other than ORDER_WIN, the public content uses the headline only, with no amount,
  until the LLM step has verified one.
- Mainboard tiers over 30 days: UNKNOWN 653, LOW 22, MEDIUM 11, HIGH 13, VERY_HIGH 1.

### 1.3 Volume: 0–4 usable filings a weekday [live]

Mainboard (not SME, not illiquid), originals, per day:

| Day | materiality ≥ 0.5 | ≥ 0.6 | tier HIGH+ |
|---|---|---|---|
| Mon 14 Sep | 1 | 1 | 0 |
| Tue 15 | 3 | 3 | 3 |
| Wed 16 | 3 | 3 | 3 |
| Thu 17 | 6 | 4 | 2 |
| Fri 18 | 3 | 3 | 2 |
| Sat 19 / Sun 20 | 3 / 2 | 0 / 0 | 0 / 0 |
| Mon 21 | 4 | 4 | 1 |
| Tue 22 | 1 | 1 | 1 |
| Wed 23 | 5 | 4 | 2 |

After the market-cap floor in §1.5, a normal weekday leaves **0–3 filings worth a reel**, and weekends leave none.
2–3 reels a day from filings alone is not reliable. The plan is 1–2 filing reels, plus deals when a
large one exists, plus a recap on Sunday. **Never pad a thin day.**

### 1.4 Real examples from the database [live]

| What | Data (as stored) |
|---|---|
| **Dilip Buildcon (DBL)**, order, filed Mon 21 Sep 10:49 (market hours) | "declared as **L-1 bidder** by REC Power Development and Consultancy Limited" for an intra-state transmission project; ₹1,265 cr; mcap ₹6,875 cr → **18.3%**; tier HIGH, materiality 0.72. Since the filing: stock −3.07% over 5 sessions, market −0.65% |
| **Skipper**, order, Wed 23 Sep 10:42 | "receipt of Order of Rs. 797 Crores for several Domestic & International T&D projects"; mcap ₹6,338 cr → **12.6%**; stock −1.85% over 3 sessions vs market −0.52% |
| **Oswal Pumps**, order, Wed 23 Sep 08:54 (pre-market) | Solar pumps for 9,937 government schools in Telangana, "Rs. 297.50 Crore approx. **(including GST)**"; mcap ₹3,124 cr → **9.5%**; stock +0.49% vs market −0.52% |
| **Bharat Dynamics (BDL)**, order, Wed 23 Sep 18:14 | ₹810.8 cr; mcap ₹42,923 cr → **1.9%** (same size as Skipper's order, a sixth of the weight) |
| **Adani Enterprises**, block deals, Fri 25 Sep | Infinite Trade and Investment Ltd **sold** 86,00,000 shares at ₹2,905 (≈ ₹2,498 cr). Adani Properties Pvt Ltd **bought** 51,50,000 (≈ ₹1,496 cr) and Adani Infra (India) Ltd **bought** 34,50,000 (≈ ₹1,002 cr). The quantities reconcile: 51.5 + 34.5 = 86 lakh |
| **Sanofi India**, block deal, Thu 24 Sep | Hoechst GmbH **sold** 35,00,000 shares at ₹3,052 (≈ ₹1,068 cr) to Sanofi Healthcare India Pvt Ltd |
| **FII / DII**, Fri 25 Sep | FII bought ₹12,327 cr, sold ₹16,021 cr, **net −₹3,694 cr**; DII bought ₹14,036 cr, sold ₹11,198 cr, **net +₹2,838 cr**. Prior: 22 Sep FII −3,810 / DII +4,120; 23 Sep FII +1,617 / DII +2,341 |
| Board meetings, next 7 days | 40 meetings; first is Aegis Logistics on 28 Sep "to consider Fund raising"; corporate actions: Aastha Spintex bonus 1:1, ex-date 28 Sep |

### 1.5 What the real rows teach: selector and wording rules

Each rule below comes from a specific row above, not from theory.

1. **Market-cap floor ≈ ₹500 cr.** Five of the week's top 15 by materiality were under ₹100 cr
   (YAANENT ₹42 cr at 39%, TUNITEX ₹99 cr at 31%, MINID ₹99 cr, NETLINK ₹44 cr, GARMNTMNTR ₹68 cr).
   A public reel that says "order worth 39% of the company" about a ₹42 cr stock is exactly the
   pump-and-dump shape SEBI chases. The dashboard's SME/illiquid exclusion is necessary but not sufficient.
2. **Dedupe across days, not just within a day.** YAANENT's ₹15.9 cr order appears on both 22 and 23 Sep
   as two unlinked originals (the revision linker works within a day). The selector must group by
   (ISIN, event type, amount ±1%, 7 days) and keep the first.
3. **"L-1 bidder" is not a won order.** DBL was *declared lowest bidder*, which comes before the award and can still
   fall through. Wording maps: `L-1` / `L1` → "declared lowest bidder"; `LoA` → "letter of award";
   `LoI` → "letter of intent"; "including GST" is said aloud when present (Oswal Pumps).
4. **Never state why a stock moved.** Aastha Spintex fell 10% on 25 Sep. The dashboard attaches its latest
   filing, a 1:1 bonus record date, which is not an explanation of anything. Public content may say "the
   latest filing was X" in a card, never "fell because".
5. **Only ORDER_WIN amounts go on screen** until the LLM evidence check has passed for other types (§1.2).
6. **Counterparty types come from a source, not from the name.** Do not call Infinite Trade or Adani Properties
   "promoter entities" unless a SAST disclosure or the shareholding pattern in our DB says so. Say the names.
7. **Data gap gate.** A missing flows day (24 Sep) or an incomplete filing day blocks that format for that day.

### 1.6 The API: what exists, what to add

All routes sit behind the family-password cookie (`POST /api/login` → signed HttpOnly cookie). `market-reels`
logs in once per run with `FAMILY_PASSWORD` from its own `.env`, and calls `http://localhost:8210`.

| Need | Endpoint today | Status |
|---|---|---|
| Day's scored filings, most material first | `GET /api/today?day=&mainboard=true` | **exists**; returns `order` (value, evidence, source), `score`, `moved`, `precedent`, `pdf_url`, `mcap_cr`, `in_market_hours` |
| Multi-day ranking (Sunday recap) | `GET /api/week?days=7&mainboard=true` | **exists** |
| Company context (name, sector, mcap, price, deals, board meetings) | `GET /api/stock/{symbol}` | **exists** |
| Biggest price moves (never shown with causes) | `GET /api/movers?window=1d` | **exists** |
| FII/DII | `GET /api/flows` | **exists** |
| Upcoming board meetings, ex-dates | `GET /api/results?days=7` | **exists** |
| Data trust gate | `GET /api/status` | **exists** |
| Market-wide block/bulk deals for a day, with ₹ value and % of mcap | — | **add** `GET /api/deals?day=&min_cr=` (today deals are only per stock inside `/api/stock`) |
| One filing with its evidence and revision chain, for QA | — | **add** `GET /api/filing/{id}` |
| Promoter stake change quarter on quarter | — | **add** `GET /api/shareholding/changes?since=` (the `shareholding` table has 1,278 rows; the portfolio read already computes prev vs latest) |
| Index close (Nifty 50 / Sensex) for the wrap card | — | **missing data**: `collect/nse/indices.py` collects index *membership*, not levels. Needs an index-history collector (already on the portfolio step-3 list) |

**`notify/telegram.py` is an empty file (0 bytes) [live]**, as are `notify/base.py` and `__init__.py`.
There is nothing to reuse yet. The Telegram poster in `market-reels` is about 30 lines of `httpx`
(`sendPhoto` with a caption); if it is written as a `Notifier` there, it can later move back into the dashboard's phase 10.

### 1.7 The machine [live]

HP 15s, **Intel Core i5-1235U** (2 performance + 8 efficiency cores, 12 threads, 15 W U-series), Intel Iris Xe,
**19.7 GB RAM** (mismatched 4 + 16 GB pair, 5 blue-screens to date), Node **v24.19.0**, **43 GB free on C:**,
no ffmpeg, no Playwright. Rendering is software-only: Remotion's hardware encoding supports only
VideoToolbox (macOS) and NVENC (NVIDIA), **not Intel Quick Sync** [doc, remotion.dev/docs/hardware-acceleration].

---

## 2. Content design

### 2.1 Which data makes a reel, which makes a card

| Data | Format | Why | Ready? |
|---|---|---|---|
| ORDER_WIN, sized, mcap ≥ ₹500 cr | **Reel** | One number, one ratio, a visible meter: the dashboard's signature | **Yes** |
| Same-day comparison of 2–3 orders | **Reel** | "Same ₹800 cr, very different weight" teaches the ratio idea | **Yes** |
| Block/bulk deal ≥ ₹250 cr with named parties | **Reel** or card | Names plus a big number; the counterparty is the story | **Yes** (needs `/api/deals`) |
| FII/DII net | **Card** (evening) | Two numbers, daily habit, zero interpretation needed | **Yes** |
| Results this week / ex-dates this week | **Card** (Monday) | A calendar is a list, not a story | **Yes** |
| Weekly top orders by size vs company | **Reel** (Sunday) | Fills the weekend gap; a leaderboard of facts | **Yes** |
| Promoter stake change for the quarter | **Card** series | Quarterly burst after shareholding filings | Needs endpoint |
| RESULT (revenue / profit YoY) | Reel in results season | Highest-interest content in India, but numbers are needed | **No**, needs phase 5 |
| ACQUISITION / FUND_RAISE / OPEN_OFFER | Reel with headline only | No trusted amount (Maithan) | Partial (no numbers) |
| CREDIT_RATING upgrades | Card | Needs `rating_action` (LLM) | **No** |
| Biggest movers of the day | **Card only, with no causes** | Causation risk (Aastha) + price-data sensitivity (§5) | Optional; the most risky format |

### 2.2 Picking the day's reels (deterministic, no model)

```
candidates = GET /api/today?day=D&mainboard=true
  keep  event_type == ORDER_WIN and score.order_to_mcap is not null
  keep  mcap_cr >= 500 and not is_sme and not is_illiquid and revision_of is null
  keep  order.source == "pdf" or evidence found in headline      # a quote exists
  drop  duplicates of (isin, event_type, value_cr ±1%) in the previous 7 days
  rank  by materiality desc, then ratio desc
  pick  top 1–2, at most one per industry
deals    = GET /api/deals?day=D&min_cr=250   -> at most one reel, the largest by ₹
fallback = if 0 picks: no filing reel today; card only
```

The materiality score is used **only to rank internally**. Its tier words (LOW … EXTREME) and the
"worth a look" label never appear in public content (§5.3).

### 2.3 Hooks for the first two seconds

The hook is the number, spoken and on screen at frame 0. There is no logo sting or intro card.

| Pattern | Example (from §1.4) |
|---|---|
| Number, then scale | "₹1,265 crore. That's almost a fifth of this company." |
| Same number, different weight | "Two orders, both about ₹800 crore. One is 13% of its company. The other, 2%." |
| Names and money | "₹2,498 crore of Adani Enterprises shares changed hands in one trade today." |
| Precision against the headline | "The headline says order. The filing says lowest bidder. Here's the difference." |
| Everyday unit | "Solar pumps for 9,937 government schools, worth a tenth of the company." |

Banned hook shapes: questions that imply direction ("Will this stock double?"), urgency ("before it's too
late"), superlatives about returns, and hooks that put the ticker ahead of the fact.

### 2.4 Length, cadence, timing

- **Length:** 25–35 s, about 70–85 spoken words. Instagram accepts 3 s–15 min and YouTube counts ≤ 3 min vertical
  as a Short [doc], so length is set by retention, not by the platforms.
- **Cadence:** weekdays 1–2 filing reels (+1 deal reel when one clears ₹250 cr); **Sunday** one recap reel
  ("the week's orders, sized"); **Monday** a calendar card; **every trading evening** the FII/DII card.
- **Timing, built around the dashboard's own schedule** (`config/schedules.yaml`): flows land 18:45, NSE EOD
  19:30, deals 20:10, outcomes 21:15, backup 21:40, doctor 21:50. So:
  - 20:30: select and build `facts.json` (filings clustered 16:00–19:00 are in by then);
  - 20:30–21:00: the Claude Code session writes scripts (the human is present);
  - **22:00–23:15: render queue**, one job at a time, after backup and doctor and before AMFI at 23:30;
  - 07:30 next morning: human review (5 min per reel);
  - **08:30 IST: post as a "before the bell" series** about the previous day's filings;
  - evening card to Telegram automatically at about 19:45, once flows and EOD are in.

### 2.5 Series formats

1. **"Filed today" / "Before the bell"**: one order, sized. The daily staple.
2. **"Same money, different weight"**: 2–3 orders from one day compared by ratio.
3. **"Who traded"**: one block deal, buyer(s) and seller named, ₹ value, share of the company it represents.
4. **"The week, sized"** (Sunday): top 5 orders of the week on one ratio axis.
5. **"FII / DII today"** (card, evening, automatic to Telegram).
6. **"Coming up"** (Monday card): results meetings and ex-dates this week for companies ≥ ₹5,000 cr.
7. Later, once phase 5 exists: **"Results in 30 seconds"** in results season.

Recurring series also help against YouTube's "inauthentic content" rule (§4.5): each format has a narrative
reason to exist, and the script varies per story; only the visual system stays fixed.

### 2.6 Five storyboards on real data

Frame is 1080×1920 at 30 fps. Every text box sits inside the safe rectangle of §7.5 (x 60–940, y 380–1250),
except captions, which sit in the band y 1080–1250. Numbers in braces are placeholders filled from
`facts.json` (§7.3). Colours follow the dashboard: navy `--accent` for size, and `--up` / `--down` used
**only** for price direction, never for event size.

**A. Filed today: Dilip Buildcon (≈ 28 s)**

| t (s) | Voice | Screen |
|---|---|---|
| 0–2.5 | "{value} crore. Almost a fifth of this company." | ₹1,265 cr counts up; the ratio meter fills to 18% in navy |
| 2.5–9 | "Dilip Buildcon told the exchange on Monday it was declared lowest bidder for a power transmission project, from REC Power Development and Consultancy." | Company name + "Declared L-1 (lowest bidder)" tag; stock photo: transmission towers, no people |
| 9–16 | "The company is worth about {mcap} crore on the market, so this bid is about {ratio} of that." | Two bars: ₹6,875 cr vs ₹1,265 cr |
| 16–23 | "Lowest bidder is not yet a signed contract. The award can still change." | Plain text card |
| 23–28 | "Since the filing the stock is {stock_pct}, the market {market_pct}. Source: BSE filing, 21 September, 10:49." | Two small figures in up/down colours; source line; "Facts, not advice" end strip |

The price beat (16–23) is **optional** and off by default until §5.2's open question is settled.

**B. Same money, different weight: Skipper vs Bharat Dynamics (≈ 30 s)**

| t | Voice | Screen |
|---|---|---|
| 0–3 | "Two orders filed on the same day. Both about {v1} crore." | Two identical ₹ bars side by side |
| 3–12 | "For Skipper, a transmission-tower maker worth about {m1} crore, that's {r1} of the company." | Left meter fills to 12.6% |
| 12–21 | "For Bharat Dynamics, worth about {m2} crore, it's {r2}." | Right meter barely moves: 1.9% |
| 21–27 | "Same money. Six times the weight. That's why we size every order against the company." | Both meters, the ratio labelled |
| 27–30 | "Source: BSE filings, 23 September." | End strip |

This is the format most likely to earn saves and shares: it teaches something, and it is still pure fact.

**C. Who traded: Adani Enterprises block (≈ 30 s)**

| t | Voice | Screen |
|---|---|---|
| 0–3 | "About {value} crore of Adani Enterprises shares changed hands in one block on Friday." | ₹2,498 cr counts up |
| 3–12 | "Seller: Infinite Trade and Investment. {qty} lakh shares at {price} rupees each." | Seller card, quantity, price |
| 12–22 | "Buyers: Adani Properties took {q1} lakh; Adani Infra (India) took {q2} lakh." | Two buyer cards whose widths add up to the seller's |
| 22–30 | "Block deals are reported by the exchange at the end of the day. Source: NSE block-deal data, 25 September." | End strip |

No claim about promoter status, motive or what it means. The names are the story.

**D. The week, sized (Sunday, ≈ 35 s)**: five horizontal meters on one log axis (the dashboard's
`RatioMeter` scale: 1% → 0, 100% → full), each revealed in 5 s with company, ₹ value and ratio. Only
mcap ≥ ₹500 cr; e.g. DBL 18.3%, Pace Digitek 14.5% (₹488.5 cr on ₹3,623 cr), Skipper 12.6%, Oswal Pumps 9.5%, Onward Technologies 7.0%.

**E. Evening card: FII / DII, 25 September (still image, 1080×1350 for feeds, 1080×1920 for Stories)**

```
FII / DII · Fri 25 Sep 2026 (provisional, cash market)
Foreign institutions   bought ₹12,327 cr   sold ₹16,021 cr   net −₹3,694 cr
Domestic institutions  bought ₹14,036 cr   sold ₹11,198 cr   net +₹2,838 cr
Last sessions (net, ₹ cr):   22 Sep  FII −3,810 / DII +4,120
                             23 Sep  FII +1,617 / DII +2,341
Source: NSE · facts only, not investment advice
```

The card lists sessions only where data exists. 24 Sep is missing in our table, so it is left out, not shown as zero.

### 2.7 Caption, hashtags, disclaimer

`caption.txt` template (Instagram; YouTube uses the same text as the description, with the source link):

```
Dilip Buildcon was declared lowest bidder for a ₹1,265 cr transmission project, about 18% of its market value.

Filed with BSE on 21 Sep 2026, 10:49 IST. Lowest bidder is not yet an award.
Numbers from the company's exchange filing; market value as of {mcap_as_of}.

Facts only. Not investment advice. Not a recommendation to buy, sell or hold.
#DilipBuildcon #BSE #NSE #StockMarketIndia #CorporateFilings
```

- 3–5 hashtags: company, exchange, one topic tag. Hashtag counts are a platform convention, not a rule, so none is claimed here.
- The first line of the caption is the fact itself, in plain English, so it survives truncation.
- The disclaimer sits in the caption and on the end strip, not in the first seconds of the video.

### 2.8 Words the QA step rejects

`buy`, `sell` (except as the deal side in "Who traded"), `hold`, `target`, `stop loss`, `multibagger`,
`rocket`, `jackpot`, `guaranteed`, `sure-shot`, `will rise/fall`, `should`, `must watch`, `don't miss`,
`opportunity`, `undervalued`, `cheap`, `because` / `due to` / `after the news` next to a price move,
tier words (`HIGH`, `EXTREME`, `material`), and any percentage return that is not "since the filing".

---

## 3. Tooling, all free

### 3.1 Render engine

| Tool | Licence | Latest release | Windows | CPU-only fit | Verdict |
|---|---|---|---|---|---|
| **Remotion** | Remotion License: **free for "an individual"**, for-profit orgs with **up to 3 employees**, non-profits; a Company License is needed only by for-profits with 4+ employees. Individuals may use it "commercially for the purpose of creating videos and images" [live, LICENSE.md on GitHub] | v4.0.529, 25 Sep [live, GitHub releases] | Yes, x64; pass props via a file, not inline JSON, on Windows [doc] | Headless Chrome, one tab per concurrent frame. **Bundles its own lightweight FFmpeg since v4.0** [doc, remotion.dev/docs/ffmpeg]; downloads Chrome Headless Shell into `node_modules/.remotion/` [doc] | **Choose.** Same React/TS skills as `web/`; the friend's Reel Factory uses it; renders stills too |
| Revideo | MIT | 0.11.0, last commit 15 Jul 2026 [live] | Yes | Headless render + audio | Maintained at low priority; the company's focus moved to its hosted product [3p] |
| Motion Canvas | MIT | 3.17.2, 14 Dec 2024; 3.18 alpha Feb 2025 [live, npm] | Yes | Renders from the browser editor; no first-class headless CLI (issues #415, #1218 open) [doc/3p] | No, can't automate |
| MoviePy | MIT | 2.2.1, 21 May 2025 [live, PyPI] | Yes | Python compositing, slow per frame [unverified] | Fallback for trivial slideshows only |
| FFmpeg only | GPLv3 (gyan.dev essentials/full 9.0.2, 19 Sep 2026) [live] | Yes | `drawtext` + `libass` captions, very light | Good for a still-plus-voice reel; no animation system |
| HTML + Playwright | Apache-2.0; Python 1.63.0, 15 Sep 2026 [live] | Yes | `recordVideo` is a real-time screen recording, default fit 800×800, **not frame-accurate** [doc] | Doing it properly means rebuilding Remotion by hand |
| Manim Community | MIT | 0.21.0, 10 Aug 2026 [live, PyPI] | Yes | Cairo renderer, 2.2× faster in 0.21 [live] | Great for maths explainers, awkward for UI-style cards |

**Render cost on this laptop.** No published benchmark exists for a 30 s 1080×1920 reel on a laptop CPU
[live, searched]. The nearest data: a 1:34 1080×1920 30 fps render took 241 s on 16 vCPU, i.e. about 12 fps, and
barely improved with more cores (Remotion issue #4949) [live]; another report puts JS-animated video at 2–4× real time on
8 vCPU (issue #4783) [live]. **Estimate for 900 frames on the i5-1235U at concurrency 2: 3–6 minutes per reel [unverified]**,
and roughly 1–1.5 GB RAM for two Chrome tabs plus the encoder [unverified]. Step 1 of the build order measures
it with `npx remotion benchmark`. Settings: concurrency 2 (not the default of half the threads, i.e. 6), JPEG
frames, H.264, no WebGL (so no `--gl=swangle`), and no `OffthreadVideo` b-roll in v1 (still images with a Ken Burns pan instead).
The docs note `angle` GL leaks memory on long renders [doc], one more reason to stay on plain CSS/SVG.

### 3.2 Voice (TTS)

| Tool | Licence | Latest | Indian voices | Local / CPU | Verdict |
|---|---|---|---|---|---|
| **Kokoro-82M** | Weights **Apache-2.0** [live, HF model card] | model v1.0 (27 Jan 2025); `kokoro` 0.9.4 (5 Apr 2025, **Python 3.10–3.12 only**); `kokoro-onnx` 0.6.1 (19 Aug 2026, MIT) [live, PyPI] | **No Indian-English voice** (US and UK English only). Hindi voices hf_alpha, hf_beta, hm_omega, hm_psi, all graded **C** (1–10 h of data); Hindi G2P goes through espeak-ng, no text splitting [live, VOICES.md, pipeline.py] | Yes; RTF ≈ 0.64–0.67 on 4 Xeon cores [3p]; needs espeak-ng (.msi) on Windows [live] | **Choose for v1**, English, US/UK voice + a lexicon |
| Piper | **GPL-3.0** since the move to OHF-Voice/piper1-gpl; old rhasspy/piper (MIT) archived 6 Oct 2025 [live] | `piper-tts` 1.8.0, 4 Sep 2026, Windows wheel [live] | Hindi: hi_IN pratham, priyamvada, rohan; **no en_IN** [live] | Very light | Hindi experiments later. GPL covers the program, not the audio it outputs |
| edge-tts | LGPLv3 on PyPI / GPL-3.0 text in the repo [live] | 7.2.8, 22 Mar 2026 [live] | **en-IN-NeerjaNeural, en-IN-PrabhatNeural, hi-IN-SwaraNeural, hi-IN-MadhurNeural** [3p voice list]; gives WordBoundary timings [live, source] | **Not local**: calls the unofficial Edge read-aloud endpoint; can 403; custom SSML blocked. Microsoft has **no public document on commercial use** (Microsoft Q&A answer, 22 Jun 2026) [live] | Best-sounding Indian English, but a grey area. Do not use on a monetised channel |
| Coqui XTTS-v2 | Coqui Public Model Licence: **non-commercial**, excludes any "direct or indirect payment arising from the use" of the model **or its output** [live]. Coqui shut down Jan 2024 [3p]; Idiap fork `coqui-tts` 0.27.5 is MPL-2.0, code only [live] | — | Hindi yes | Heavy | **No**, the licence rules out a monetised channel |
| AI4Bharat Indic Parler-TTS | Apache-2.0, 0.9B params, Hindi + English [live] | — | Yes | CPU possible, heavy for this RAM [assessment] | Later, if Hindi becomes a goal |
| AI4Bharat IndicF5 | MIT, 0.4B [live] | — | 11 Indic languages | Voice cloning from a reference clip; slow on CPU | Only with the user's own voice as the reference |

**Choice.** Kokoro in `market-reels` with its own **Python 3.12** venv (uv can pin it; the dashboard stays on 3.13).
Kokoro will say "crore", "lakh", "Sensex" and company names with a US or UK accent and possibly wrong stress;
`guides/lexicon.yaml` maps them to phonetic spellings (e.g. "crore" → "krore"), checked by ear in step 2 [unverified how well].
**The user's own voice** is the upgrade: 25 s of reading per reel is about 2 minutes a day and removes the accent
problem outright. Record into the same folder and keep the same alignment step.

### 3.3 Word timings for captions

| Tool | Licence | Latest | Note |
|---|---|---|---|
| **faster-whisper** | MIT | 1.2.1, 31 Oct 2025 [live] | `word_timestamps=True`; small model int8 did 13 min of audio in 1 m 42 s using ~1.5 GB on an i7-12700K [live, README]. A 30 s clip is seconds |
| whisperX | BSD-2 | 3.8.6, 25 May 2026, Python ≤ 3.12 [live] | wav2vec2 alignment; Hindi not in the default align models [live] |
| stable-ts | MIT | 2.19.1; **repo archived 30 May 2026** [live] | Has `align()` for known text. Frozen; don't build on it |

We write the script, so we know every word. Plan: (1) use Kokoro's own token timings if the pipeline exposes
them [unverified; test in step 2]; (2) otherwise run faster-whisper `small.en` int8 on the clip and match
its words to the script, keeping the script's spelling (and our placeholders' formatted numbers) on screen. Transcription
is used only for *timing*, never as caption text, so "twelve sixty-five" in the audio still shows as "₹1,265 cr".

### 3.4 Stock imagery and video

| Source | Rate limit | Attribution | Restrictions that matter here |
|---|---|---|---|
| **Pexels** | 200 req/h, 20,000/month [live, API docs] | Licence: optional. **API terms: "a prominent link to Pexels"** where API results are used; photographer credit requested [live] | "Identifiable people may not appear in a bad light or in a way that is offensive"; "Don't imply endorsement of your product by people or brands on the imagery" [live, licence] |
| **Pixabay** | 100 req / 60 s per key [live] | Not required by the licence; show the source when displaying search results [live] | Results **must be cached 24 h**; no permanent hotlinking; no mass downloads; no "immoral or illegal" use "especially Content which features recognisable people"; no "misleading or deceptive" use; visible trademarks not for commercial use [live] |
| Unsplash | 50 req/h demo; production by application [live] | **Credit to Unsplash and photographer on every display, and hotlinking is mandatory** [live, API terms] | Incompatible with burned-in offline video. **Don't use.** Search results also mix in paid Unsplash+ photos [3p] |

**Rules for `market-reels`:** pull from Pexels (videos and photos) and Pixabay by search term per industry
("transmission tower", "solar pump", "factory floor"), download once into `assets/cache/` and reuse. Credit
"Visuals: Pexels" in every caption. **No identifiable faces next to a number, a price move or a company name**:
a stock face beside "₹1,265 cr" reads as that company's person or as an endorsement, which breaches both
licences' spirit. People only in generic scenes (hands on a machine, a crowd at distance). Never Unsplash.

### 3.5 Fonts

All **SIL OFL 1.1**: Geist (the dashboard's font), Inter, IBM Plex (Reserved Font Name "Plex"),
Noto Sans Devanagari, Mukta, Hind [live, licence files]. The OFL FAQ explicitly allows "video titling",
commercial use, no attribution needed; only selling the font file itself is barred [live, openfontlicense.org].
Use **Geist** so the channel looks like the dashboard; Noto Sans Devanagari for any Hindi. Whether Geist has the
₹ glyph (U+20B9) is **[unverified]**; step 1 renders "₹1,265 cr" and checks. Fallback: Inter or Noto Sans for the ₹ character.

### 3.6 Music

- **Default: no music.** A clear voice over a quiet tone is enough for a 30 s facts reel, and it removes all Content
  ID risk. No platform rule requiring music was found [unverified: no official statement either way].
- **YouTube Audio Library**: copyright-safe and monetisable **on YouTube** [live]. Use **outside YouTube (Instagram) is
  not confirmed** in official text; third parties disagree [3p]. Don't use Audio Library tracks for Instagram.
- **Pixabay Music**: free licence, but some tracks (shield icon) are registered with Content ID, so claims happen and
  have to be disputed with a Pixabay certificate; Instagram may mute [live, Pixabay FAQ]. Only non-shield tracks, if any.
- **Instagram**: business accounts get the Meta Sound Collection, not the full library [3p]. The **Instagram Audio API**
  can attach "audio that has been authorized for third party use" at creation, but only with the Facebook Login
  variant of the API, with no preview [live, developers.facebook.com].

### 3.7 Image cards

| Option | Licence | Fit |
|---|---|---|
| **Remotion `still`** | same as §3.1 | **Choose.** Same components, fonts and tokens as the reels; Chrome shapes Devanagari and ₹ natively |
| Pillow 12.3 (installed) | MIT-CMU [live] | Fast and tiny for English. **Complex scripts need Raqm, and Windows wheels need a self-built FriBiDi DLL** to enable it; without it Devanagari conjuncts break [live, Pillow docs]. A PR to fix this is still open (#9926) [live] |
| satori / `next/og` `ImageResponse` | MPL-2.0 | Flexbox subset only, TTF/OTF/WOFF only, 500 KB bundle limit in `next/og` [live]. Devanagari quality unverified |
| Playwright screenshot | Apache-2.0 | Faithful, but a second headless browser stack on this machine |

One render stack (Remotion) for reels, covers and cards means one design system and one QA. Pillow stays the
emergency fallback for an English-only card if Node is broken.

---

## 4. Posting and automation

### 4.1 Instagram (Graph API)

- Two variants: **Instagram API with Instagram Login** (professional account only, no Facebook Page needed) and **with
  Facebook Login for Business** (account linked to a Page). Business and Creator accounts both work [live].
- **Standard Access is enough when the app serves only accounts you own**: no App Review, no Business Verification
  (those are for Advanced Access) [live].
- Reels: create a container with `media_type=REELS` and a **public `video_url`**, then publish [live]. A resumable
  upload to `rupload.facebook.com` is documented; whether it works with Instagram Login is **[unverified]**.
- **Limit: 100 API-published posts per rolling 24 h** (carousels count as one) [live]. We need 1–3.
- Video spec: MP4/MOV, moov atom at the front, H.264/HEVC, closed GOP, 4:2:0, AAC ≤ 48 kHz 128 kbps, 23–60 fps,
  ≤ 1920 px wide, ≤ 25 Mbps, 3 s–15 min, ≤ 300 MB; `cover_url` and `thumb_offset` supported [live].
- Tokens: long-lived 60 days, refreshable after 24 h via `GET /refresh_access_token`; **a missed refresh means
  re-login**, so a weekly refresh job is part of the automation [live].
- **Hosting the public URL for ₹0:** the dashboard plan already includes a Cloudflare Tunnel. Expose
  `market-reels/out/` on a path with a random, one-time name for the few minutes of a publish, then remove it.
  No third-party host, and nothing kept online. Needs the Cloudflare step to be done first.
- Insights: `views`, `reach`, `saved`, `shares`, `likes`, `comments`, `total_interactions`,
  `ig_reels_avg_watch_time` (with `instagram_business_manage_insights`) [live].

### 4.2 YouTube (Data API v3)

- Quota changed: `videos.insert` now has **its own bucket of 100 calls/day** (upload cost fell from ~1,600 units to
  ~100 on 4 Dec 2025; separate buckets from 1 Jun 2026) [live, revision history]. Quota is no longer the constraint.
- **The constraint: "All videos uploaded via the videos.insert endpoint from unverified API projects created after
  28 July 2020 will be restricted to private viewing mode"** until the project passes Google's audit [live].
  Whether the owner can flip such a video to public by hand is **[unverified]**.
- Shorts through the API are an ordinary upload; a video ≤ 3 min, square or vertical, is a Short [live].
  `thumbnails.set` does not apply to Shorts [3p].
- `status.containsSyntheticMedia` can be set on upload [doc]; not needed for a generic narrator (§4.5).
- **Recommendation: upload by hand** (YouTube Studio, 1 minute per Short) for the whole 90-day experiment. Apply for the
  audit only if the channel continues.

### 4.3 X

**There is no free API tier any more.** New free sign-ups closed on 6 Feb 2026 [3p]; pricing is pay-per-use
from prepaid credits: **$0.015 per post, $0.20 for a post with a URL** [live, docs.x.com pricing]. One card a day
without a link would be about $0.45/month. That is small, but it is not ₹0, and it needs a card on file.
**Recommendation: post cards to X by hand from the phone, or skip X until the other platforms show traction.**

### 4.4 Telegram

Free Bot API; the bot must be an **admin of the channel** with posting rights; photos ≤ 10 MB, other files ≤ 50 MB;
about 1 message/s per chat and 20/min in a group [live, Bot API docs/FAQ]. **Recommendation: fully automatic** for the
evening card and a link to each reel, after QA passes. It is also the lowest-stakes place to find accuracy
problems before they reach Instagram.

### 4.5 Platform policy risk for an automated channel

- **YouTube "inauthentic content"** (renamed from "repetitious content" on 15 Jul 2025) does not monetise "AI-generated
  content made with generic or unoriginal templates giving the impression of mass production", "image slideshows,
  templated storylines, or scrolling text with minimal or no narrative" [live, support.google.com/youtube/answer/1311392].
  This is **the largest structural risk** for this project. Mitigations: a narrative per reel written in the Claude Code
  session, several formats (§2.5), comparison and context rather than reading the filing aloud, and the user's own voice when possible.
- **YouTube AI disclosure** is required for realistic synthetic people or events; **not** for scripts, captions or
  a voice-over that imitates no real person [live]. A generic Kokoro narrator appears to need no label [3p, consistent with live].
- **Meta** labels photorealistic synthetic video and realistic synthetic audio [doc]; whether a synthetic narrator alone
  triggers "AI info" on Instagram is **[unverified]**.

### 4.6 Manual vs automatic, per platform

| Platform | Days 1–30 | Days 31–90 |
|---|---|---|
| Telegram channel | **Automatic** (card + reel link) | Automatic |
| Instagram Reels | Manual from phone, from `~/Downloads/<slug>/` | Graph API after an "approve" step, if the tunnel is ready |
| YouTube Shorts | Manual (Studio) | Manual (audit only if continuing) |
| X | Manual cards, optional | Manual, optional |

---

## 5. Legal and regulatory (India)

Not legal advice. Everything here is how a careful reading applies to *this* channel; items marked [unverified] need
a professional if the channel grows or takes money.

### 5.1 SEBI: the finfluencer framework is association-based

- **What was notified.** SEBI (Intermediaries) (Amendment) Regulations 2024, notification **SEBI/LAD-NRO/GN/2024/201**,
  made 26 Aug 2024 and in force on Gazette publication on **29 Aug 2024**. It inserts **Reg. 16A**; parallel rules went into
  the SECC Regulations (44B) and DP Regulations (82B) [live, sebi.gov.in regulations page].
- **The rule, Reg. 16A(1).** "No person regulated by the Board or the agent of such a person shall have any direct or indirect
  association, with another person who– (i) provides advice or any recommendation, directly or indirectly, in respect of or
  related to a security or securities, unless the person is registered with or otherwise permitted by the Board …; or (ii) makes
  any claim, of returns or performance expressly or impliedly …" [live].
- **"Association"** (Explanation 2) = "(a) a transaction involving money or money's worth; (b) referral of a client;
  (c) interaction of information technology systems; (d) any other association of a similar nature" [live].
- **Education carve-out** (Explanation 4): "another person" excludes "a person who is engaged in investor education, provided
  that such a person does not, directly or indirectly, indulge in" (i) or (ii) [live].
- **Circular SEBI/HO/MIRSD/MIRSD-PoD-1/P/CIR/2024/143, 22 Oct 2024**: regulated entities had 3 months to end existing
  arrangements with such persons; a "specified digital platform" route was left open (consulted on; no final circular found) [live].
- **Circular SEBI/HO/MIRSD/MIRSD-PoD-1/P/CIR/2025/11, 29 Jan 2025** (FAQs; now marked "updated on May 8, 2026") [live]. FAQ 8,
  original wording: a person "engaged solely in education … should not be using the market price data of the preceding three
  months to speak/talk/display the name of any security including using any code name of the security in his/her talk/speech,
  video, ticker, screen share etc. indicating the future price, advice or recommendation related to security or securities" [live].
  FAQs 13–14: payments, referrals, shared client data and branding/marketing tie-ups are all "association" [live].
- **Changed on 8 May 2026:** circular **HO/47/17/12(11)2025-MRD-POD3/I/11107/2026**, "Norms for sharing and usage of price data
  for educational purposes", replaces "three months" with **"thirty days"**, and the exchanges' one-day *sharing* lag with 30 days,
  **effective 1 Jul 2026**; NISM keeps one-day data for its simulation lab [live]. The "three-month condition" is out of date.
- **From 1 May 2026** (circular HO/(79)2026-MIRSD-PODMMC, 26 Feb 2026) regulated entities and their agents must show their
  registered name and registration number on the handle's home page "as well as at the beginning of each of the videos/content"
  [live]. It applies to this channel only if the user ever registers.
- **What catches an unregistered person directly** is not Reg. 16A but: doing IA/RA business without registration (IA Regs
  reg. 3, RA Regs reg. 3, SEBI Act s.12), and **PFUTP Reg. 4(2)(k)**: "disseminating information or advice through any media,
  whether physical or digital, which the disseminator knows to be false or misleading in a reckless or careless manner and which
  is designed to, or likely to influence the decision of investors dealing in securities" [live, quoted in the Sathe order].
  **For a filings channel, 4(2)(k) is the rule a careless wrong number would meet**, which is why §7.4 exists.
- **Enforcement shape.** Avadhut Sathe Trading Academy, interim order QJA/KV/MIRSD/MIRSD-SEC-1/31823/2025-26, 4 Dec 2025:
  "unregistered investment advisory and research analyst services under the guise of stock market education while using live
  market trading data", trade calls, WhatsApp tips, testimonial videos of "supernormal profits"; ₹601.37 cr collected, about
  ₹546 cr to be disgorged [live, order PDF]. "Baap of Chart" (25 Oct 2023): buy/sell calls as "education" and "95% accuracy"
  claims; ₹17.2 cr refund [doc/3p]. Both cases: **calls + performance claims + money from followers.**

**What it means here.** The channel is not a regulated entity and has no association with one, so Reg. 16A does not bind it.
Its effect is commercial: brokers, AMCs and RAs cannot pay, sponsor or refer to the channel unless it gives no advice and makes
no performance claims. A daily channel naming securities with same-week prices **cannot lean on the "solely education"
carve-out** (read conservatively, that needs no named stock with price data from the last 30 days). It has to stand on simply
*not* advising, not recommending and not claiming performance, and on being accurate (PFUTP).

### 5.2 Research Analyst regulations: where "facts" end

- "Research report", RA Regs reg. 2(1)(w): a communication "that includes research analysis or research recommendation or an
  opinion concerning securities … providing a basis for investment decision". Exclusions include "(i) comments on general trends
  in the securities market; (ii) discussions on the broad-based indices; (iii) commentaries on economic, political or market
  conditions; … (vii) statistical summaries of financial data of the companies" [live, consolidated RA Regs PDF, Aug 2026].
- "Research services", reg. 2(1)(wa) (from 16 Dec 2024), includes research reports, buy/sell/hold calls, targets, stop-losses and
  model portfolios, given to "clients or other persons or group of persons or **general public**" [live].
- "Consideration", reg. 2(1)(fa): "any form of economic benefit … directly or indirectly … whether from client or otherwise"
  [live]. **Ad or sponsor revenue plausibly counts.**
- **No media carve-out in the RA Regs.** The IA Regs' definition of investment advice has a proviso for advice through a medium
  "widely available to the public"; the RA Regs have no equivalent [live, both PDFs].
- **Honest assessment:** "Company X filed an order of ₹A; its market value is ₹B; that is C%" is a neutral statistical summary of
  a public disclosure and **probably not** a research report. It is not a safe harbour: risk rises with ranking framed as a
  signal, evaluative words ("huge", "game-changer"), anything forward-looking or about price, and monetisation tied to stocks.
  So these dashboard features stay out of public content:
  - the materiality **tier** words and "worth a look";
  - **precedent** statistics ("the last 5 similar filings were followed by a median +3%"), an implied performance claim;
  - any causal link between a filing and a price move;
  - **"moved since the filing"**: a fact, but recent price data naming a security. **Off by default**; open question §12.
  - The ratio is shown as plain arithmetic ("about 18% of its market value"), never with a judgement word.
- **If opinions are ever wanted: SEBI RA registration (individual).**
  - Qualification (reg. 7): graduate degree (or CFA) **plus NISM Series XV** (Research Analyst); the old post-graduate / 5-years
    rule was dropped from 16 Dec 2024 [live, Master Circular HO/38/12/11(1)2026-MIRSD-POD/I/4360/2026, 6 Feb 2026].
  - SEBI fees for individuals (Second Schedule, from 25 Jul 2024): **application ₹2,000, registration ₹3,000, renewal ₹1,000
    every 5 years** [live]. (The ₹5,000 / ₹10,000 figures in many blogs are outdated.)
  - Deposit, lien-marked to the RAASB (BSE): **₹1 lakh up to 150 clients**, ₹2 lakh 151–300, ₹5 lakh 301–1,000, ₹10 lakh above
    [live, Master Circular §1.2]. BSE's RAASB fee about ₹10,000 for 5 years + GST [3p]. NISM exam about ₹1,500 per attempt [3p].
  - Fee cap ₹1.51 lakh per family per year for individual clients; part-time RA allowed with disclosures [live].
  - A different project with its own compliance load. Not recommended during the experiment.

### 5.3 Rules the channel adopts (enforced by QA, §7.4)

1. Never buy/sell/hold/target/stop-loss, in any wording, including "should", "worth watching", "opportunity".
2. No return or performance claims, no precedent statistics, no hit rates.
3. No tier labels, no "top picks", no "worth a look", no judgement words about size.
4. No cause attached to a price move.
5. No paid groups, no tips, no DMs offering help, no referral links to brokers.
6. Every post names its source (BSE/NSE filing, date, time) and carries "Facts only. Not investment advice."
7. Sponsorship from a SEBI-regulated entity triggers a legal review before acceptance (§6.3).

### 5.4 Exchange data and copyright

- **NSE Terms of Use** [live, nseindia.com/static/nse-terms-of-use]: "User agrees that any information or content or data on the
  Website / Mobile Application shall not be copied, modified, reverse engineer, reproduced, uploaded, transmitted, posted …
  disseminated, distributed, displayed, performed, broadcasted, published, hyperlinked, sold … in any form, without prior written
  permission of NSE." "All information (including any real time information) … is the exclusive property of NSE."
- **NSE Data Usage and Sharing Policy** [live]: "Market Data" includes "real time … delayed data, end of day data, historical data
  … and corporate data"; media are licensed "Subscribers". A 15-minute-delayed cash-market display licence is listed at
  ₹90,000 domestic "per medium" [live, NSE tariff PDF].
- **BSE** [live, from the site's disclaimer script]: "Any reproduction, redistribution or transmission, for consideration or
  otherwise, of any such information contained on the Website is strictly prohibited and would constitute a breach of the laws
  of India."
- **SEBI** sets no delay rule for end users; circular SEBI/HO/MRD/MRD-PoD-3/P/CIR/2024/56 (24 May 2024) bars exchanges and
  intermediaries from sharing *real-time* data with third parties [live].
- **Honest assessment.** The terms are contractual and aimed at copying the websites and feeds. The announcements are the
  companies' own mandatory disclosures (companies also publish them on their own sites [unverified]); prices are facts. Quoting
  one filing amount, one closing price or one deal line per post, attributed, in our own words and design, is **low risk but not
  zero**. What exchanges act against is feeds, apps and scraping-and-republishing. So: **end-of-day figures only, a few numbers
  per post, never tables, screenshots of exchange pages, PDFs, tickers or anything resembling a price feed.** The dashboard's own
  collection is scraping; the channel must never expose the dashboard or its data publicly.
- **Copyright (India).** Section 52(1)(a)(iii), Copyright Act 1957: fair dealing for "the reporting of current events and current
  affairs" [3p, indiankanoon]. Bare facts are not protected (*Eastern Book Co. v D.B. Modak*, SC 2007), nor titles (*Krishika Lulla*,
  SC 2015); the Delhi HC rejected "hot news" protection for facts such as match scores (*Akuate v Star India*, 2013) [all 3p].
  Rule: state facts in our words; never copy news outlets' headlines or text. RSS news is context for the human only.
- **Company logos**: nominative use under s.30(1) of the Trade Marks Act 1999 (honest, necessary, no implied sponsorship) [3p].
  Low risk if small beside the name; safer is **no logos at all in v1**. The name in Geist is enough.

### 5.5 Advertising and IT Rules

- **ASCI influencer guidelines** [live, ASCI PDF]: disclosure applies when there is a "material connection" with an advertiser;
  labels such as "Ad", "Sponsored", "Collaboration", "Paid Partnership", "#Ad". **Addendum 2 (17 Aug 2023)**: for BFSI content on
  stocks/investments, influencers "should be registered with SEBI and their SEBI registration number should be stated with their
  name & qualifications"; those without qualifications "can share generic information". Not triggered while the channel takes no
  money; any sponsorship is labelled.
- **"Endorsement Know-hows!"** (Department of Consumer Affairs, 20 Jan 2023): disclose material connections "clearly, prominently" [doc].
- **IT Rules 2021, Part III** [live, MeitY consolidated text]: rule 2(1)(t) excludes from "publisher of news and current affairs
  content" "any individual or user who is not transmitting content in the course of **systematic business, professional or
  commercial activity**"; rule 2(1)(m) news content includes "analysis … about recent events primarily of … economic … nature".
  **A monetised daily channel arguably falls inside Part III**, and then **Rule 18** asks the publisher to furnish its details to
  the **Ministry of Information and Broadcasting** within 30 days and file periodic compliance reports. The Bombay HC (14 Aug 2021)
  and Madras HC stayed Rules 9(1) and 9(3) (code of ethics, oversight), **not Rule 18**; the challenges are pending before the
  Delhi HC [3p]. Whether a solo, unmonetised creator is caught is uncertain; it becomes a real question once the channel earns (§12).

---

## 6. Monetisation, honestly

### 6.1 YouTube

| | Today [live, support.google.com/youtube/answer/13429240] | New applicants from 1 Feb 2027 [live, blog.youtube 10 Aug 2026; 1,000 subs from 3p] |
|---|---|---|
| Fan funding (memberships, Thanks) | 500 subs + 3 public uploads in 90 days + 3,000 watch hours (12 mo) **or** 3M Shorts views (90 days) | unchanged |
| Ad revenue | 1,000 subs + 4,000 hours **or 10M Shorts views in 90 days** | 1,000 subs + 8,000 hours **or 20M Shorts views in 90 days**; Shorts ad revenue needs a recurring 10M qualified views per trailing 90 days |

- Shorts revenue share: **45%** of the creator's allocation from the country's Shorts pool, allocated by engaged views;
  music reduces the share [live, answer/12504220]. India is eligible [live].
- **Shorts RPM in India ≈ ₹5–30 per 1,000 views** (~$0.02–0.05) [3p, upgrowth.in, fluxnote]. At 10M views in 90 days
  that is roughly ₹50,000–3,00,000 per quarter **after** crossing a bar that most finance Shorts channels never reach.
  Plan for ₹0 in the 90-day window.

### 6.2 Instagram

Gifts on Reels have been available in India since 2023 [doc]; claimed thresholds (500 followers for gifts, 10k for
subscriptions) are [3p]. Reels bonuses or ad revenue share in India in 2026: **[unverified]**. Realistic path:
branded content (the "Paid partnership" label).

### 6.3 Sponsors, and who is blocked

- **SEBI-regulated entities** (brokers, AMCs, PMS, RAs, IAs, their distributors and APs) may associate only with a channel that
  gives no advice and makes no performance claims. Taking their money also brings the 30-day price-data condition into play
  (§5.1). **Possible but constraining; legal review first.**
- **Unregulated sponsors** (data tools, books, courses without stock calls, fintech utilities not regulated by SEBI): open,
  with an ASCI label.
- Never: referral links to trading apps, paid Telegram groups, "premium calls".

### 6.4 Telegram and newsletter

Telegram channel ad revenue share: 50% to public channels with ≥ 1,000 subscribers, paid in TON via Fragment [live, telegram.org];
whether ads are served in India is **[unverified]**. Telegram Stars (paid posts, reactions) exist [doc]. A free email
newsletter (e.g. the weekly "sized" list) is the most durable audience asset and costs ₹0 on free tiers [unverified provider terms].

**Bottom line:** the channel's realistic return in 90 days is a portfolio piece (data pipeline → automated media with
provenance checks) and a small, owned audience. Income is a possibility after month six at the earliest, not a plan.

---

## 7. Architecture for `market-reels`

### 7.1 Repo layout (the friend's shape, adapted)

```
market-reels/                         private repo, never public
├── CLAUDE.md                         how a session makes today's reels: read facts, write script.json, never type digits
├── guides/
│   ├── style.md                      tone, hook patterns (§2.3), formats (§2.5), colour rules
│   ├── compliance.md                 §5.3 rules + banned words (§2.8), the source of qa/wording.py
│   ├── lexicon.yaml                  pronunciations: crore, lakh, Sensex, tricky company names
│   └── feedback-log.md               dated notes from the owner after each review; sessions read it first
├── pipeline/                         Python 3.12 (uv), package market_reels
│   ├── api.py                        login + typed GETs to the dashboard (localhost:8210)
│   ├── select.py                     §2.2 rules → picks.json
│   ├── facts.py                      picks → facts.json (every number with its source + evidence quote)
│   ├── tts.py                        Kokoro, lexicon applied → voice.wav
│   ├── align.py                      word timings → words.json
│   ├── qa/  numbers.py wording.py safezone.py media.py freshness.py
│   ├── post/ telegram.py instagram.py (later)
│   ├── ledger.py                     posted items + metrics (SQLite, facts only)
│   └── cli.py                        reels select | script-check | render | qa | out | post | metrics
├── render/                           Remotion project (TypeScript)
│   ├── src/formats/ FiledToday.tsx SameMoney.tsx WhoTraded.tsx WeekSized.tsx
│   ├── src/cards/  FlowsCard.tsx ComingUp.tsx
│   ├── src/ui/     RatioMeter.tsx (port of web/components/RatioMeter.tsx), Caption.tsx, SafeZone.tsx, tokens.ts
│   └── public/fonts/ Geist, Noto Sans Devanagari
├── assets/cache/                     downloaded Pexels/Pixabay files (+ credit json)
├── work/<date>/<slug>/               facts.json script.json voice.wav words.json qa.json (deleted after 7 days)
└── out → %USERPROFILE%\Downloads\<date>-<slug>\ reel.mp4 cover.png caption.txt qa.txt   (deleted after 7 days)
```

The design tokens (`--accent`, `--up`, `--down`, `--tier-*`, the cream/navy palette, Geist) are copied into `tokens.ts`,
so a reel looks like the dashboard. The event-size meter stays navy (size is neither good nor bad) and green/red stay reserved for price direction.

### 7.2 Pipeline stages

| # | Stage | Runs | Output | Load |
|---|---|---|---|---|
| 1 | **freshness** | `/api/status`; the day's filing count vs BSE ROWCNT; flows/deals present | go / no-go | trivial |
| 2 | **select** | §2.2 on `/api/today` (+ `/api/deals`) | `picks.json` | trivial |
| 3 | **facts** | per pick: values, mcap + as-of, filed time, evidence quote, `pdf_url`, formatted strings (₹1,265 cr / "twelve hundred sixty-five crore") | `facts.json` | trivial |
| 4 | **script** | **Claude Code session** (human present): reads `facts.json`, `guides/*`, the last 20 lines of `feedback-log.md`; writes `script.json` (beats, voice text with `{placeholders}`, screen text, format, b-roll search terms) | `script.json` | none on the laptop |
| 5 | **script-check** | no digits outside placeholders; all placeholders exist in facts; banned words; 70–85 words | pass/fail | trivial |
| 6 | **tts** | Kokoro, placeholders resolved to spoken forms, lexicon applied | `voice.wav` | ~10–30 s CPU [unverified] |
| 7 | **align** | TTS timings or faster-whisper small.en int8 | `words.json` | ~10–20 s [unverified] |
| 8 | **render** | `npx remotion render` (concurrency 2), then `remotion still` for the cover | `reel.mp4`, `cover.png` | **3–6 min, the only heavy step** [unverified] |
| 9 | **qa** | §7.4 | `qa.json`; failure blocks output | light |
| 10 | **out** | copy to `Downloads/<date>-<slug>/` + `caption.txt` + human-readable `qa.txt` | folder | trivial |
| 11 | **post** | Telegram automatic; IG/YT manual (§4.6) | ledger row | trivial |
| 12 | **metrics** | weekly: manual CSV from Insights/Studio, later the IG Insights API | ledger | trivial |

Stages 1–3 and 6–11 are scripts. Stage 4 is the only place a model writes words, and the model never writes a number.

### 7.3 The script contract: numbers never come from the model

```json
{
  "format": "FiledToday",
  "pick_id": 123456,
  "beats": [
    {"voice": "{value_cr_spoken}. Almost a fifth of this company.",
     "screen": {"big": "{value_cr_fmt}", "meter": "ratio"}},
    {"voice": "{company} told the exchange on {filed_day} it was declared lowest bidder for a power transmission project, from {counterparty_headline}.",
     "screen": {"tag": "Declared L-1 (lowest bidder)"}, "broll": "transmission tower"}
  ]
}
```

QA rejects any digit, ₹ sign or percent in `voice`/`screen` text that did not come from a placeholder. The renderer fills
placeholders from `facts.json` only. A hallucinated number therefore cannot reach the video; the worst case is a
wrong *word*, which the human review catches.

### 7.4 QA checks (all must pass; `qa.txt` lists each one for the human)

1. **Freshness**: the day is complete (our count = BSE ROWCNT); mcap as-of ≤ 7 days old; flows/deals present for card formats.
2. **Number vs source filing**: download `pdf_url` (BSE AttachLive → AttachHis), extract text with pdfplumber, normalise
   whitespace and Indian digit grouping, and require that (a) the evidence quote occurs in the PDF text and (b) the amount
   (e.g. "797", "1265", "297.50") occurs inside that quote with the unit word (crore/lakh/million) within ~40 characters.
   The PDF is read in memory and discarded ("facts, not documents").
3. **Arithmetic**: ratio recomputed = value_cr / mcap_cr, matches to 0.1 pp; deal value = qty × price; buyer quantities sum to the seller's.
4. **Wording**: §2.8 list; the L-1/LoA/LoI mapping applied; "including GST" present if the evidence says so; no cause near a price figure.
5. **Dedupe**: not posted in the last 7 days (ledger, by ISIN + event + amount).
6. **Safe zones**: each text layer declares its box (Remotion components emit a layout JSON at render). QA asserts every
   box lies inside the rectangle of §7.5, and renders stills at 0 s, the midpoint and the last second with the IG and YT
   overlays drawn on, for the human's review sheet.
7. **Media**: ffprobe (Remotion ships ffprobe with its FFmpeg [unverified CLI name]) confirms H.264, AAC 48 kHz, 30 fps,
   1080×1920, moov at front (faststart), 20–40 s, audio present, loudness around −14 LUFS [unverified target], file < 100 MB.
8. **Caption**: disclaimer present, source line present, ≤ 5 hashtags, a Pexels credit if b-roll was used.

### 7.5 Safe zones for 1080×1920

- **Instagram/Meta (Reels ads guidance)**: keep ~14% top, ~35% bottom and ~6% each side clear, i.e. about **270 px top,
  670 px bottom, 65 px sides**; the right-hand button column makes the bottom-right deeper [doc/3p: Meta help page body did
  not load; numbers from snippets and 3p guides]. Organic Reels have a similar overlay.
- **YouTube Shorts**: no pixel spec from Google. 3p templates use **380 px top, 380 px bottom, 60 px left, 120 px right** [3p].
- **One rectangle for both: x 60–940, y 380–1250** (880 × 870 px). Captions sit in the bottom band of that rectangle
  (y 1080–1250); the hook number around y 520–760. Full-bleed backgrounds and b-roll may use the whole frame; text may not.

### 7.6 Keeping the laptop's load low

- One render at a time via a lock file; the queue runs **22:00–23:15**, after the dashboard's backup (21:40) and doctor
  (21:50) and before AMFI (23:30), so no two heavy things overlap.
- Remotion concurrency 2 (not the default of 6 on 12 threads), JPEG intermediate frames, no WebGL, no video b-roll in v1.
- Kokoro and faster-whisper run as separate short processes, never alongside a render.
- Refuse to start if free RAM < 4 GB or the last dashboard job run is still open.
- After any blue-screen: the `work/` folder is disposable, and a rerun is idempotent per slug.
- Estimated nightly total for 2 reels + 1 card: ~10–15 minutes of CPU [unverified until step 1 measures].

### 7.7 Feedback log

`guides/feedback-log.md` is dated lines in the owner's words, e.g.:

```
2026-10-03  Hook on DBL too slow; number should land by 1.0 s, not 2.5 s.
2026-10-03  "Krore" still sounds American. Try "kuh-rore".
2026-10-05  Viewers asked what L-1 means. Keep the one-line explanation every time.
```

`CLAUDE.md` tells every session to read the last 20 entries before writing a script, and to propose (not apply) changes
to `style.md` when the same note appears three times.

### 7.8 What is kept

Following the project's "facts, not documents" rule: rendered files and work folders are deleted after **7 days**
(Downloads included, once posted). The permanent record is the **ledger**: one row per post with the facts used
(company, ISIN, amounts, source filing id), platform post ids, and the metrics snapshots. No PDFs, no video archive.

---

## 8. Growth measurement and the stop rule

### 8.1 What to read, where

| Metric | Instagram (Insights / API) | YouTube (Studio / Analytics API) | Why it matters |
|---|---|---|---|
| Views per reel | `views` | views (counting changed 31 Mar 2025 and 27 Aug 2026 [live]); engaged views for money | reach |
| Retention | `ig_reels_avg_watch_time` | average view duration; "viewed vs swiped away" (Studio) | hook quality: the one metric the feedback log should chase |
| Saves + shares per 1,000 views | `saved`, `shares` | shares | usefulness, the signal the "Same money" format should win |
| Follows per reel | profile activity | `subscribersGained` | compounding |
| Telegram | members, views per post | — | owned audience |
| Accuracy | ledger: corrections issued | same | the hard constraint |
| Effort | minutes per day (self-logged) | — | sustainability |

A weekly 10-minute export into the ledger (manual for the first 30 days) is enough.

### 8.2 Checkpoints

- **Day 30:** 30–45 reels posted. Look for (a) which format has the best retention and saves per 1,000, and (b) whether any
  reel beat 5× the median. Cut the worst format. If effort > 45 min/day, simplify (fewer formats, own voice off).
- **Day 60:** median views per reel over days 31–60 vs days 1–30. Growth under 1.5× means the hook, the format or
  the posting time is wrong; change one thing at a time, recorded in the feedback log.
- **Day 90: stop/continue.**

### 8.3 The stop rule (decided now, applied mechanically on day 90)

**Continue** if **all** of:
1. median views per reel over days 61–90 ≥ **1,000** on Instagram or YouTube, **or** ≥ **3×** the days 1–30 median;
2. **zero** wrong numbers published (a correction counts as one); and
3. the median day took ≤ **30 minutes** of the user's time.

**Stop** (archive the repo, keep the dashboard) if any one of these fails, or immediately on any regulator/exchange notice
or platform strike. Stopping is a successful outcome for a 90-day experiment: the pipeline stays a portfolio piece.

---

## 9. Build order: small steps, each one shippable

| # | Step | Done when |
|---|---|---|
| 0 | **Fix the data gap** in the dashboard: get the collectors running (filings stale since 23 Sep; flows missing 24 Sep). Not a `market-reels` task, but everything depends on it | `/api/status` green for 5 straight weekdays |
| 1 | Create `market-reels`; Remotion hello-world with Geist, a ₹ glyph, one navy meter; **measure** `npx remotion benchmark` at concurrency 1/2/4 on this laptop | a 30 s 1080×1920 test MP4; render time and peak RAM written into `guides/style.md` |
| 2 | Kokoro in a Python 3.12 venv; lexicon v1; say "₹1,265 crore, 18% of Dilip Buildcon" | a WAV the owner accepts; test whether Kokoro returns word timings |
| 3 | `api.py` + `select.py` + `facts.py` against the live dashboard | `picks.json` / `facts.json` for a real day, reproducing §1.4's rows |
| 4 | Dashboard: add `GET /api/filing/{id}` and `GET /api/deals` (small read functions + routes, one-way layer rules intact) | both answer < 0.1 s |
| 5 | `qa/numbers.py` + `qa/wording.py` + `script-check` | the DBL, Skipper and Oswal facts pass; a doctored "₹1,256 cr" and "declared winner" fail |
| 6 | The `FiledToday` format end to end, manual script | first `reel.mp4`, `cover.png`, `caption.txt` in `Downloads/`; the owner reviews |
| 7 | `CLAUDE.md` + `guides/*` + the script contract; one Claude Code session writes a day's scripts | a session produces valid `script.json` with no digits on first or second try |
| 8 | Alignment + captions + safe-zone QA with overlay stills | captions in sync by ear; the safe-zone check fails on a deliberately misplaced box |
| 9 | Telegram bot + channel; the `FlowsCard` still posts automatically at 19:45 | 5 consecutive trading evenings posted with no human touch |
| 10 | **Start the 90-day clock**: manual IG + YT posting of 1–2 reels/weekday | day 1 posted; ledger row written |
| 11 | `SameMoney`, `WhoTraded`, `WeekSized` formats | each used at least once in week 2 |
| 12 | The ledger + weekly metrics export | the 30-day review can be done from the ledger alone |
| 13 | (Day 31+, optional) Instagram Graph API publishing via the Cloudflare Tunnel URL, behind an "approve" command | one reel published by API after approval |
| 14 | (Only if continuing at day 90) YouTube API audit; results reels after phase 5; Hindi voice trial with Piper or the user's voice | — |

---

## 10. Chosen tools: all ₹0

| Purpose | Tool | Licence | Cost |
|---|---|---|---|
| Video + stills render | Remotion 4.x (bundled FFmpeg, Chrome Headless Shell) | Remotion License, free for an individual [live] | ₹0 |
| Voice | Kokoro-82M via `kokoro` (Python 3.12) | Apache-2.0 weights [live] | ₹0 |
| Voice upgrade | The user's own recordings | own | ₹0 |
| Word timings | Kokoro timings, else faster-whisper small.en int8 | MIT [live] | ₹0 |
| Script writing | Claude Code session (existing subscription) | — | ₹0 extra |
| Stock visuals | Pexels API (primary), Pixabay API (secondary) | Pexels / Pixabay licences; Pexels link required by API terms [live] | ₹0 |
| Fonts | Geist; Noto Sans Devanagari for Hindi | SIL OFL 1.1 [live] | ₹0 |
| Music | none by default | — | ₹0 |
| PDF check | pdfplumber (already a dependency) | MIT | ₹0 |
| Cards | Remotion `still`; Pillow fallback | as above; MIT-CMU [live] | ₹0 |
| Telegram posting | Bot API via httpx | free service [live] | ₹0 |
| Instagram posting | manual → Graph API (Standard Access) | Meta platform terms | ₹0 |
| YouTube posting | manual via Studio | — | ₹0 |
| X | manual from phone (API is pay-per-use) | — | ₹0 manual |
| Public URL for IG API | Cloudflare Tunnel (already planned) | free plan | ₹0 (needs the domain decision from doc 01) |
| Ledger | SQLite (stdlib) | public domain | ₹0 |

---

## 11. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| **A wrong number published** (regex misread like Maithan, unit error, L-1 as "won") | Medium without QA | Placeholders only; PDF re-check; ORDER_WIN-only amounts; human review before every post; corrections in the ledger count toward the stop rule |
| **Stale or incomplete data** (as today: filings stopped 23 Sep) | High right now | Freshness gate blocks the run; build step 0 first |
| Read as investment advice / RA violation | Low if §5.3 holds | No tiers, precedents, causes or calls; disclaimer; no money from regulated entities without review |
| Pump-and-dump association (microcaps) | Medium | ₹500 cr floor; no SME/illiquid; never the same stock twice in 7 days |
| YouTube "inauthentic content" demonetisation | **High** for templated output | Per-reel narrative, several formats, comparison/teaching angle, own voice |
| Exchange terms of use | Low for quoted facts | EOD only, a few numbers per post, attribution, no screenshots/tables/PDFs |
| Voice quality (no Indian-English Kokoro voice) | High | Lexicon; own-voice path; accept "clear" over "native" |
| **Laptop crash during render** (faulty RAM) | Real | Night window, concurrency 2, one job, idempotent reruns, RAM check before start, memory test still the top priority |
| Instagram token expiry / API change | Medium | Weekly refresh job; manual posting always works |
| Thin days (0 usable filings) | Frequent | Post nothing; recap on Sunday; cards keep the rhythm |
| Effort creep beyond 30 min/day | Medium | Stop rule includes effort; automate only the stable steps |

---

## 12. Open questions for the user

1. **Price beat on or off?** "Since the filing the stock is −3.1%, the market −0.7%" is a fact, but it is price data naming a
   security within 30 days. Default here: **off**. Turn it on only if you accept that it would block any future sponsorship
   from brokers or AMCs.
2. **Your own voice from day 1, or Kokoro first?** Your voice fixes the accent and helps against YouTube's inauthentic-content
   rule, at about 2 minutes a day.
3. **Language:** English only for 90 days, or a Hindi track later (Piper hi_IN / Kokoro Hindi grade C / own voice)?
4. **Channel name and handle**, and whether your name appears anywhere (it affects the IT Rules Rule 18 / MIB question once the channel earns, and
   any future RA registration).
5. **Cloudflare**: is the domain/tunnel from doc 01 happening soon? It gates Instagram API publishing (step 13).
6. **Market-cap floor**: ₹500 cr, or higher (₹1,000 cr) for extra caution?
7. **Movers card**: include a "biggest moves, latest filing listed, cause not stated" card, or leave movers out entirely (safer)?
8. **Posting time**: 08:30 "before the bell" about the previous evening's filings, or same evening at ~21:00?
9. **X at all?** Manual only, or skip until Instagram/YouTube show traction?
10. **Legal check**: worth a one-time paid consultation with a securities lawyer before month 3, or only if a sponsor appears?

### Could not verify (carry into the build)

Remotion render time and RAM on this laptop · whether Kokoro returns word timings and how "crore" sounds · whether Geist has ₹ ·
whether a private-locked API upload on YouTube can be made public by hand · the resumable IG upload with Instagram Login ·
YouTube Audio Library use outside YouTube · the BSE "personal, non-commercial use" wording · the RAASB (BSE) fee · whether exchanges have
acted against small creators · whether Rule 18 of the IT Rules reaches a solo creator in practice · Instagram monetisation in India in 2026 · whether Telegram serves ads in India.
