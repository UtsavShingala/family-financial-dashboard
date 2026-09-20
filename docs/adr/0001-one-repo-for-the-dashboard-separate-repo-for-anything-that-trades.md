# 0001 — One repo for the dashboard; a separate repo for anything that trades

Date: 2026-09-20 · Status: accepted

## Context
The dashboard is one product for one audience (the family): stock pages, daily list, results, IPO,
portfolio, other markets, alerts. We briefly used an `apps/api` + `apps/web` layout and moved back to
`src/financial_dashboard` + `web/` because there is one Python package and one site.
The question came up whether that choice blocks a future automated trading bot.

## Decision
- Everything that is a page of the same site, for the same users, reading the same database lives in
  this repo: alerts, IPO, portfolio, results, new markets, chat over stored filings, mobile/PWA,
  holdings import, paper trading, research/backtests.
- Anything that can lose money by itself, holds broker credentials, serves a different user, or must be
  started/stopped independently lives in a **separate repo**. A live trading bot is all four.
- The bot never imports dashboard code. It consumes outputs only: the read API or a read-only database
  user over scored events and point-in-time data. It writes its orders/fills back for measurement.
- This would hold under either folder layout; repo layout is not the boundary, process + credentials are.

## Preconditions before a bot is even started
1. Phase 4 measurement shows an effect that survives realistic transaction costs.
2. Two to three months of paper trading inside this repo following the "worth a look" list.
3. Current SEBI rules for retail API/algo orders checked with the broker (framework introduced in 2025;
   details have been changing). Auto-execution stays out of scope of this repo permanently.

## Consequences
- No restructuring needed now or later; the dashboard keeps a stable read contract (API + DB views).
- The dashboard repo can be shown publicly without exposing trading logic or secrets.
- A dashboard bug cannot touch a live order; a bot failure cannot take down the family's site.
