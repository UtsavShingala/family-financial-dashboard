"""Reconciliation: does what we hold match what the exchanges say? Repair what does not.

Runs at scheduler start (catch-up after the PC was off) and nightly after midnight (which also
picks up filings made between the last sweep of the day and 00:00). It
- fetches the NSE price files for any trading day of the last month we do not have
- refreshes the instrument master if it is stale
- compares our filing count per day with BSE's own ROWCNT and re-sweeps short or missing days
- fills ISINs on filings that lacked one

Each step stands alone. BSE has refused this machine since September 2026, and while the scrip
master was the first step its 403 ended every run before the NSE price repair, so the week the
PC was off in November left holes in the price history that nothing filled. Prices go first now,
over a longer window, and a step that fails is reported at the end without stopping the others.
"""

import logging
from datetime import date, time, timedelta

from sqlalchemy import func, select, update

from financial_dashboard.collect.bse import announcements
from financial_dashboard.collect.bse.announcements import REFERER
from financial_dashboard.collect.nse import holidays
from financial_dashboard.core.http import Client
from financial_dashboard.core.time import now_ist, today_ist
from financial_dashboard.db.models import Announcement, DailyBar, Instrument
from financial_dashboard.db.session import session
from financial_dashboard.jobs import bse_gate, collect, pipeline

log = logging.getLogger(__name__)

EOD_PUBLISHED_AFTER = time(19, 30)
# prices are checked further back than filings: a fortnight with the PC off must still heal
PRICE_WINDOW_DAYS = 30


def plan_repairs(
    days: list[date],
    db_counts: dict[date, int],
    bse_counts: dict[date, int | None],
    trading_days: set[date],
    bar_days: set[date],
) -> tuple[list[date], list[date]]:
    """Pure decision: which days to re-sweep, which days need price files."""
    resweep = [
        d for d in days if bse_counts.get(d) is not None and db_counts.get(d, 0) < bse_counts[d]
    ]
    return resweep, missing_price_days(days, trading_days, bar_days)


def missing_price_days(
    days: list[date], trading_days: set[date], bar_days: set[date]
) -> list[date]:
    """Pure: trading days in the window with no NSE price file stored."""
    return [d for d in days if d in trading_days and d not in bar_days]


def run(days: int = 7, price_days: int = PRICE_WINDOW_DAYS) -> dict:
    today = today_ist()
    window = [today - timedelta(days=i) for i in range(days - 1, -1, -1)]
    errors: list[str] = []

    # 1. NSE prices: needs nothing from BSE
    price_window = [today - timedelta(days=i) for i in range(price_days - 1, -1, -1)]
    with session() as s:
        bar_days = set(
            s.scalars(select(DailyBar.date).where(DailyBar.date.in_(price_window)).distinct())
        )
    eod_ready = now_ist().time() >= EOD_PUBLISHED_AFTER
    trading_days = {
        d for d in price_window if holidays.is_trading_day(d) and (d < today or eod_ready)
    }
    eod_fetched = []
    for d in missing_price_days(price_window, trading_days, bar_days):
        try:
            res = collect.collect_eod(d)
        except Exception as e:  # one bad day must not stop the next
            log.exception("reconcile: price file for %s failed", d)
            errors.append(f"prices {d}: {type(e).__name__}")
            continue
        if res.get("upserted"):
            eod_fetched.append(d)

    # 2. instruments, so re-swept filings resolve to ISINs
    instruments_refreshed = False
    with session() as s:
        newest = s.scalar(select(func.max(Instrument.mcap_as_of)))
    stale = newest is None or newest < collect.last_trading_day(today)
    if stale and bse_gate.allowed(today):
        try:
            collect.collect_instruments(today)
            instruments_refreshed = True
            bse_gate.record(True, today)
        except Exception as e:
            log.exception("reconcile: instrument refresh failed")
            if bse_gate.is_refusal(e):
                bse_gate.record(False, today)
            else:
                errors.append(f"instruments: {type(e).__name__}")

    # 3. what we hold vs what BSE says, and re-sweep short days
    with session() as s:
        db_counts = dict(
            s.execute(
                select(Announcement.filed_on, func.count())
                .where(Announcement.source == "BSE", Announcement.filed_on.in_(window))
                .group_by(Announcement.filed_on)
            ).all()
        )
    bse_counts: dict[date, int | None] = {}
    if bse_gate.allowed(today):  # in a BSE cool-down this is skipped, not failed
        try:
            with Client(referer=REFERER) as client:
                bse_counts = {d: announcements.rowcount(d, client) for d in window}
            bse_gate.record(True, today)
        except Exception as e:
            log.exception("reconcile: BSE filing counts failed")
            if bse_gate.is_refusal(e):
                bse_gate.record(False, today)
            else:
                errors.append(f"filing counts: {type(e).__name__}")
    resweep, _ = plan_repairs(window, db_counts, bse_counts, set(), set())
    for d in resweep:
        log.info(
            "reconcile: %s has %d of %s filings, re-sweeping", d, db_counts.get(d, 0), bse_counts[d]
        )
        try:
            pipeline.process_day(d, refresh=True)
        except Exception as e:
            log.exception("reconcile: re-sweep of %s failed", d)
            errors.append(f"re-sweep {d}: {type(e).__name__}")

    # 4. fill ISINs that became resolvable
    with session() as s:
        sub = (
            select(Instrument.isin)
            .where(Instrument.bse_scrip_cd == Announcement.bse_scrip_cd)
            .scalar_subquery()
        )
        res = s.execute(
            update(Announcement)
            .where(Announcement.isin.is_(None), sub.is_not(None))
            .values(isin=sub)
            .execution_options(synchronize_session=False)
        )
        backfilled = res.rowcount or 0

    # 5. verify
    with session() as s:
        after = dict(
            s.execute(
                select(Announcement.filed_on, func.count())
                .where(Announcement.source == "BSE", Announcement.filed_on.in_(window))
                .group_by(Announcement.filed_on)
            ).all()
        )
    still_short = [
        d.isoformat() for d in window if bse_counts.get(d) and after.get(d, 0) < bse_counts[d]
    ]
    out = {
        "days": days,
        "resweeped": len(resweep),
        "resweeped_days": ",".join(d.isoformat() for d in resweep),
        "eod_fetched": len(eod_fetched),
        "eod_fetched_days": ",".join(d.isoformat() for d in eod_fetched),
        "instruments_refreshed": instruments_refreshed,
        "isin_backfilled": backfilled,
        "still_short": ",".join(still_short),
        "ok_days": sum(
            1 for d in window if bse_counts.get(d) is not None and after.get(d, 0) >= bse_counts[d]
        ),
    }
    if still_short:
        log.warning("reconcile: still short after repair: %s", still_short)
    if errors:
        # the repairs that could run have run; the job still shows as failed on the Status page
        raise RuntimeError(f"reconcile finished with errors: {'; '.join(errors)} | {out}")
    return out
