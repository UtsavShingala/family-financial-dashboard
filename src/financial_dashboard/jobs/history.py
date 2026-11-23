"""One-off history fill for the events module, agreed with Utsav on 23 Nov 2026.

Four steps, each its own command so they run one at a time:
- corporate_actions: dividends, splits, bonuses with an ex-date from 1 Jan 2024 (~32 requests)
- deals: bulk and block deals from 1 Jan 2026 (~22 requests, CSV: the JSON stops at 70 rows)
- announcements: every NSE filing from 1 Jan 2026 to the start of the daily sweep (~190),
  processed headline-only (no PDFs, no intraday bars), then their price reactions measured
- results: every holding's quarterly results since Dec 2019 with the day each came out (~1,330)

Requests are 20-25 s apart, at random, as Utsav asked: a fixed beat looks more like a robot.
Each finished unit (a month, a request window, a company) is written to data/history_fill.json,
so a run can be stopped and started again without asking NSE twice for the same thing.
"""

import json
import logging
import random
import time
from collections.abc import Callable
from datetime import date, timedelta

from sqlalchemy import func, select

from financial_dashboard.collect.nse import announcements as nse_announcements
from financial_dashboard.collect.nse import events, results
from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.core.settings import settings
from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import Holding, Instrument, QuarterResult
from financial_dashboard.db.session import session, upsert
from financial_dashboard.jobs import collect
from financial_dashboard.jobs.backfill import MAX_FAILS_IN_A_ROW, failure_pause

log = logging.getLogger(__name__)

GAP_S = (20.0, 25.0)
ACTIONS_FROM = date(2024, 1, 1)
DEALS_FROM = date(2026, 1, 1)
FILINGS_FROM = date(2026, 1, 1)
RESULTS_FROM = date(2019, 12, 31)  # the quarter reported in January 2020, inside the price history
# NSE cuts a filings range at about 3,000 rows; a window this full is fetched again day by day
FILINGS_CAP = 2900


class Pacer:
    """Waits a random 20-25 s before every request but the first."""

    def __init__(self, sleep: Callable[[float], None] = time.sleep, gap=GAP_S) -> None:
        self.sleep, self.gap, self.first, self.asked = sleep, gap, True, 0

    def wait(self) -> None:
        if not self.first:
            self.sleep(random.uniform(*self.gap))
        self.first = False
        self.asked += 1


def _progress_path():
    return settings.data_dir / "history_fill.json"


def load_progress() -> dict[str, list[str]]:
    p = _progress_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def mark_done(step: str, key: str) -> None:
    prog = load_progress()
    prog.setdefault(step, [])
    if key not in prog[step]:
        prog[step].append(key)
    p = _progress_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(prog, indent=1), encoding="utf-8")


def months(start: date, end: date) -> list[tuple[date, date]]:
    """Calendar months from `start` to `end`, the last one cut at `end`. Pure."""
    out, d = [], start.replace(day=1)
    while d <= end:
        nxt = (d.replace(day=28) + timedelta(days=4)).replace(day=1)
        out.append((max(d, start), min(nxt - timedelta(days=1), end)))
        d = nxt
    return out


def filing_windows(start: date, end: date) -> list[tuple[date, date]]:
    """One request window per weekday, each also holding the weekend days before it, so
    Saturday filings ride with Monday's request. Pure."""
    out, lo, d = [], start, start
    while d <= end:
        if d.weekday() < 5:
            out.append((lo, d))
            lo = d + timedelta(days=1)
        d += timedelta(days=1)
    if lo <= end:  # a range ending on a weekend
        out.append((lo, end))
    return out


def _run(step: str, units: list[tuple[str, Callable[[], dict]]], pacer: Pacer) -> dict:
    """Run each unit not yet done, with the failure backoff of the price backfill."""
    done = set(load_progress().get(step, []))
    todo = [(k, fn) for k, fn in units if k not in done]
    log.info("history %s: %d of %d units to do", step, len(todo), len(units))
    totals: dict[str, int] = {}
    failed: list[str] = []
    fails_in_a_row = 0
    note = ""
    for n, (key, fn) in enumerate(todo, 1):
        try:
            got = fn()
        except Exception:
            log.exception("history %s: %s failed", step, key)
            failed.append(key)
            fails_in_a_row += 1
            if fails_in_a_row >= MAX_FAILS_IN_A_ROW:
                note = f"stopped: {fails_in_a_row} failures in a row at {key}"
                break
            time.sleep(failure_pause(fails_in_a_row))
            continue
        fails_in_a_row = 0
        mark_done(step, key)
        for k, v in got.items():
            if isinstance(v, int):
                totals[k] = totals.get(k, 0) + v
        log.info("history %s: %s done (%d of %d) %s", step, key, n, len(todo), got)
    return {
        "units": len(units),
        "done_before": len(done),
        "failed": ",".join(failed),
        "requests": pacer.asked,
        "note": note,
        **totals,
    }


def fill_corporate_actions(pacer: Pacer | None = None) -> dict:
    pacer = pacer or Pacer()
    end = date(2026, 8, 31)  # the daily job has everything from 19 Aug 2026 on
    with NseClient() as c:

        def unit(lo: date, hi: date) -> Callable[[], dict]:
            def run() -> dict:
                pacer.wait()
                rows = events.fetch_corporate_actions_range(lo, hi, c)
                return {"rows": collect.store_corporate_actions(rows)}

            return run

        return _run(
            "corporate_actions",
            [(lo.strftime("%Y-%m"), unit(lo, hi)) for lo, hi in months(ACTIONS_FROM, end)],
            pacer,
        )


def fill_deals(pacer: Pacer | None = None) -> dict:
    """Also mends the daily job's gaps since mid-October, when it was reading the capped JSON."""
    pacer = pacer or Pacer()
    with NseClient() as c:

        def unit(lo: date, hi: date) -> Callable[[], dict]:
            def run() -> dict:
                rows: list[dict] = []
                for deal_type, opt in events.DEAL_TYPES:
                    pacer.wait()
                    text = c.get_csv(
                        "bulk_block",
                        {
                            "optionType": opt,
                            "from": lo.strftime("%d-%m-%Y"),
                            "to": hi.strftime("%d-%m-%Y"),
                        },
                    )
                    rows += events.parse_deals_csv(text, deal_type)
                return {"rows": collect.store_deals(rows)}

            return run

        return _run(
            "deals",
            [(lo.strftime("%Y-%m"), unit(lo, hi)) for lo, hi in months(DEALS_FROM, today_ist())],
            pacer,
        )


def _first_swept_day() -> date:
    """The first day the daily NSE sweep covered: the fill stops the day before."""
    from financial_dashboard.db.models import Announcement

    with session() as s:
        first = s.scalar(
            select(func.min(Announcement.filed_on)).where(Announcement.source == "NSE")
        )
    return first or today_ist()


def fill_announcements(pacer: Pacer | None = None) -> dict:
    from financial_dashboard.jobs.pipeline import process_day
    from financial_dashboard.measure import outcomes

    pacer = pacer or Pacer()
    end = _first_swept_day() - timedelta(days=1)
    with NseClient() as c:

        def fetch(lo: date, hi: date) -> dict[date, list[dict]]:
            pacer.wait()
            days = nse_announcements.sweep(lo, hi, c)
            if lo < hi and sum(map(len, days.values())) >= FILINGS_CAP:
                log.info("filings %s..%s near the cap: asking day by day", lo, hi)
                days = {}
                d = lo
                while d <= hi:
                    pacer.wait()
                    days.update(nse_announcements.sweep(d, d, c))
                    d += timedelta(days=1)
            return days

        def unit(lo: date, hi: date) -> Callable[[], dict]:
            def run() -> dict:
                days = fetch(lo, hi)
                filings = passed = 0
                for d, rows in sorted(days.items()):
                    if len(rows) >= FILINGS_CAP:
                        log.warning("filings %s: %d rows, may be cut short", d, len(rows))
                    out = process_day(d, source="NSE", rows=rows, pdfs=False, bars=False)
                    filings += out["filings"]
                    passed += out["passed_stage1"]
                return {"filings": filings, "events": passed}

            return run

        out = _run(
            "announcements",
            [(hi.isoformat(), unit(lo, hi)) for lo, hi in filing_windows(FILINGS_FROM, end)],
            pacer,
        )
    # price reactions for every filing now on record: no requests, prices are already stored
    out["outcomes"] = outcomes.compute(
        lookback_days=(today_ist() - FILINGS_FROM).days + 30, limit=1_000_000
    )["upserted"]
    return out


def _holdings() -> list[tuple[str, str]]:
    with session() as s:
        return list(
            s.execute(
                select(Instrument.isin, Instrument.nse_symbol)
                .join(Holding, Holding.isin == Instrument.isin)
                .where(Instrument.nse_symbol.is_not(None))
                .distinct()
                .order_by(Instrument.nse_symbol)
            ).all()
        )


def choose_basis(filings: list[dict], stored: list[str]) -> str:
    """The basis this company's figures are kept on: what is stored already, else consolidated
    when most quarters have it, else standalone. One basis per company keeps the trailing year
    from mixing the two. Pure."""
    if stored:
        return max(set(stored), key=stored.count)
    quarters = {f["period_end"] for f in filings}
    cons = {f["period_end"] for f in filings if f["basis"] == "consolidated"}
    return "consolidated" if quarters and len(cons) * 2 >= len(quarters) else "standalone"


def fill_results(pacer: Pacer | None = None, symbols: list[str] | None = None) -> dict:
    pacer = pacer or Pacer()
    held = _holdings()
    if symbols:
        held = [(i, s) for i, s in held if s in symbols]
    with NseClient() as c:

        def unit(isin: str, sym: str) -> Callable[[], dict]:
            def run() -> dict:
                pacer.wait()
                filings = results.parse_old_list(results.fetch_old_list(sym, c))
                pacer.wait()
                filings += results.parse_list(results.fetch_list(sym, c))
                announced = results.first_announced(filings)
                with session() as s:
                    stored = list(
                        s.execute(
                            select(QuarterResult.period_end, QuarterResult.basis).where(
                                QuarterResult.isin == isin
                            )
                        ).all()
                    )
                basis = choose_basis(filings, [b for _, b in stored])
                have = {p for p, _ in stored}
                latest = results.latest_per_quarter(filings)
                pick: dict[date, dict] = {}
                for f in latest:  # the chosen basis, else the other one for that quarter
                    if f["period_end"] >= RESULTS_FROM and (
                        f["period_end"] not in pick or f["basis"] == basis
                    ):
                        pick[f["period_end"]] = f
                files = empty = 0
                for end, f in sorted(pick.items()):
                    if end in have:
                        continue
                    pacer.wait()
                    data = c.get_bytes(f["xbrl"])
                    files += 1
                    if not data:
                        continue
                    q = results.parse_xbrl(data.decode("utf-8", errors="replace"))
                    empty += q["eps"] is None
                    with session() as s:
                        upsert(
                            s,
                            QuarterResult,
                            [
                                {
                                    "isin": isin,
                                    "period_end": end,
                                    "basis": f["basis"],
                                    "eps": q["eps"],
                                    "profit_cr": q["profit_cr"],
                                    "revenue_cr": q["revenue_cr"],
                                    "xbrl_url": f["xbrl"][:300],
                                    "announced_at": announced.get(end),
                                }
                            ],
                            ["isin", "period_end", "basis"],
                        )
                with session() as s:
                    dated = collect.store_announced(s, isin, announced)
                return {
                    "quarters": files,
                    "no_eps": empty,
                    "dated": dated,
                    "dates_known": len([e for e in announced if e >= RESULTS_FROM]),
                }

            return run

        return _run("results", [(f"{sym} {isin}", unit(isin, sym)) for isin, sym in held], pacer)


STEPS = {
    "corporate_actions": fill_corporate_actions,
    "deals": fill_deals,
    "announcements": fill_announcements,
    "results": fill_results,
}
