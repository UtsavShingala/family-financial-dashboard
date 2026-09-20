"""Reconciliation: does what we hold match what the exchanges say? Repair what does not.

Runs at scheduler start (catch-up after the PC was off) and nightly after midnight (which also
picks up filings made between the last sweep of the day and 00:00). For the last N days it
- compares our filing count per day with BSE's own ROWCNT and re-sweeps short or missing days
- fetches the NSE price files for any trading day we do not have
- refreshes the instrument master if it is stale, then fills ISINs on filings that lacked one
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
from financial_dashboard.jobs import collect, pipeline

log = logging.getLogger(__name__)

EOD_PUBLISHED_AFTER = time(19, 30)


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
    fetch_eod = [d for d in days if d in trading_days and d not in bar_days]
    return resweep, fetch_eod


def run(days: int = 7) -> dict:
    today = today_ist()
    window = [today - timedelta(days=i) for i in range(days - 1, -1, -1)]

    # 1. instruments first, so re-swept filings resolve to ISINs
    with session() as s:
        newest = s.scalar(select(func.max(Instrument.mcap_as_of)))
    instruments_refreshed = False
    if newest is None or newest < collect.last_trading_day(today):
        collect.collect_instruments(today)
        instruments_refreshed = True

    # 2. what we hold vs what BSE says
    with session() as s:
        db_counts = dict(
            s.execute(
                select(Announcement.filed_on, func.count())
                .where(Announcement.source == "BSE", Announcement.filed_on.in_(window))
                .group_by(Announcement.filed_on)
            ).all()
        )
        bar_days = set(s.scalars(select(DailyBar.date).where(DailyBar.date.in_(window)).distinct()))
    with Client(referer=REFERER) as client:
        bse_counts = {d: announcements.rowcount(d, client) for d in window}

    eod_ready = now_ist().time() >= EOD_PUBLISHED_AFTER
    trading_days = {d for d in window if holidays.is_trading_day(d) and (d < today or eod_ready)}
    resweep, fetch_eod = plan_repairs(window, db_counts, bse_counts, trading_days, bar_days)

    # 3. repair
    for d in resweep:
        log.info(
            "reconcile: %s has %d of %s filings, re-sweeping", d, db_counts.get(d, 0), bse_counts[d]
        )
        pipeline.process_day(d, refresh=True)
    eod_fetched = []
    for d in fetch_eod:
        res = collect.collect_eod(d)
        if res.get("upserted"):
            eod_fetched.append(d)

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
        "instruments_refreshed": instruments_refreshed,
        "isin_backfilled": backfilled,
        "still_short": ",".join(still_short),
        "ok_days": sum(
            1 for d in window if bse_counts.get(d) is not None and after.get(d, 0) >= bse_counts[d]
        ),
    }
    if still_short:
        log.warning("reconcile: still short after repair: %s", still_short)
    return out
