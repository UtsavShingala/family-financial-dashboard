# Research — what NSE can replace now that BSE refuses this machine (2026-11-22)

BSE's API has answered 403 to this machine since 23 Sep 2026. Three things depended on it: the
filing history (phase 4), "from whom" on order filings, and company figures (EPS, P/E, ROE). Each
was probed against NSE today with one request. Tags as in doc 00: **[live]** = fetched today.

## 1. NSE moved its data API to nseindia.in

Since about 20 Nov 2026 every `www.nseindia.com/api/...` call answers `301 Moved Permanently` to
the same path on `www.nseindia.in`, which serves the same JSON [live]. `config/routes.yaml` now
points there. Daily price files on `nsearchives.nseindia.com` did not move [live]; the XBRL
links in the results API already point at `nsearchives.nseindia.in` [live].

## 2. Filing history — available

`/api/corporate-announcements?index=equities&from_date=15-03-2024&to_date=15-03-2024` returned
**510 filings** for one past day [live]. A range request is capped at about 3,000 rows [live: a
10-day catch-up stopped after 5 days], so history is one request per trading day:
about **1,650 requests** for 2020-01-01 to 2026-09 (plus the filing PDFs, if order wins are to be
sized: roughly 2-5% of filings). At the backfill's pace (one request every 20 s) that is about
9 hours, best run after the price backfill and in nightly batches.

## 3. "From whom" on order filings — solved without new requests for new filings

Of 355 order filings on record, **0** had a counterparty: only the LLM path filled it, and there
is no LLM key by choice. All 355 PDFs had been read during processing [live]. Five real PDFs show
four layouts of SEBI's disclosure row "Name of the entity awarding the order(s)/contract(s)":
value after the label, inside it, over several lines, or (one company) "International Client".
One letter had no table but a subject line "Receipt of Order from <client>". One table held two
orders in two columns that PDF text extraction interleaves.

Built: `extract/rules/counterparty.py` (table row → subject line → headline; nothing for two-column
tables or values naming nobody), tested on those five texts. New filings get it from today.
**Back-filling the 355** means reading their PDFs again: 355 requests, about 12 minutes. Ask first.

## 4. Company figures — partly

- `/api/quote-equity?symbol=TCS` (symbol and sector P/E): **403** [live]. Not usable.
- `/api/corporates-financial-results?index=equities&symbol=TCS&period=Quarterly`: **200**, 162 rows
  with period, consolidated or standalone, audited, broadcast time and an **XBRL link** per filing
  [live]. EPS, net profit and revenue can be read from the XBRL (standard Ind-AS tags), and P/E
  computed from our own price and trailing-four-quarter EPS. ROE needs equity, which only the
  half-year balance sheet carries.
- Cost: one list request plus about four XBRL files per company per refresh: about 380 requests
  for the 76 holdings, about 2,500 for the Nifty 500. Quarterly is enough (EPS changes once a
  quarter). Ask first.

## What needs a yes before it runs

| Job | Requests | When |
|---|---|---|
| Filing history 2020 → Sep 2026 | ~1,650 (+ PDFs for sizing) | after the price backfill, nightly batches |
| "From whom" for the 355 old order filings | 355, once | any time |
| Company figures from NSE results (holdings) | ~380 a quarter | quarterly |
| Corporate actions 2020 → Aug 2026 (splits, bonuses, dividends) | ~75, once | any time |
| Index closes (Nifty 500 yardstick) | 1 a day | daily, with the price file |
| Symbol-change list refresh | 1 a week | weekly |
