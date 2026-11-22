"""Price history backfill: one NSE delivery file per past trading day, slowly.

Deliberately gentle on the machine and on NSE: one day at a time, a pause between days, one
small transaction per day, nothing held in memory between days. It can be stopped at any point
and run again; days already in daily_bar are skipped, and so are days NSE had no file for
(exchange holidays), which are remembered in data/eod/closed_days.txt.

Only the delivery file is fetched. The ISIN comes from the instrument table, which halves the
downloads compared with the daily job.
"""

import logging
import time
from collections.abc import Callable
from datetime import date, timedelta

from sqlalchemy import select

from financial_dashboard.collect.bse import eod as bse_eod
from financial_dashboard.collect.nse import eod
from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.collect.nse.holidays import special_sessions
from financial_dashboard.core.http import Client
from financial_dashboard.core.routes import route
from financial_dashboard.core.settings import settings
from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import BseDailyBar, DailyBar, Instrument
from financial_dashboard.db.session import session, upsert

log = logging.getLogger(__name__)

MAX_EMPTY_STREAK = 3
MAX_FAILS_IN_A_ROW = 4
FAILURE_PAUSE_S, FAILURE_PAUSE_MAX_S = 60.0, 300.0


def failure_pause(fails_in_a_row: int) -> float:
    """Seconds to wait after the nth failure in a row: 1 min, 2 min, 3 min ... at most 5."""
    return min(FAILURE_PAUSE_MAX_S, FAILURE_PAUSE_S * fails_in_a_row)


# No history before this day, for any data: it keeps the February-March 2020 crash in the record
# (a start in April 2020 would begin at the COVID low and flatter every return).
EARLIEST_HISTORY = date(2020, 1, 1)


def closed_days_path():
    return settings.data_dir / "eod" / "closed_days.txt"


def load_closed_days() -> set[date]:
    path = closed_days_path()
    if not path.exists():
        return set()
    return {date.fromisoformat(x) for x in path.read_text(encoding="utf-8").split()}


def remember_closed_day(day: date) -> None:
    path = closed_days_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(day.isoformat() + "\n")


def plan_days(
    today: date,
    days_back: int,
    have: set[date],
    closed: set[date],
    special: set[date] | frozenset[date] = frozenset(),
    earliest: date = EARLIEST_HISTORY,
) -> list[date]:
    """Pure: trading days in the window we still need, newest first so recent history fills first.

    A trading day is a weekday, or a weekend day on the special-sessions list. Missing one of those
    is not a small gap: the next session's PREV_CLOSE is the weekend close, so the weekend's whole
    move silently drops out of every return chained from close / prev_close.
    """
    out = []
    for i in range(1, days_back + 1):
        d = today - timedelta(days=i)
        if d < earliest:
            break
        if (d.weekday() < 5 or d in special) and d not in have and d not in closed:
            out.append(d)
    return out


def backfill_prices(
    days_back: int = 370,
    max_days: int | None = None,
    pause_s: float = 20.0,
    sleep: Callable[[float], None] = time.sleep,
    since: date | None = None,
) -> dict:
    """`since` overrides `days_back`: load every missing trading day from that date on."""
    today = today_ist()
    if since is not None:
        days_back = (today - max(since, EARLIEST_HISTORY)).days
    with session() as s:
        have = set(s.scalars(select(DailyBar.date).distinct()))
        isin_by_symbol = dict(
            s.execute(
                select(Instrument.nse_symbol, Instrument.isin).where(
                    Instrument.nse_symbol.is_not(None)
                )
            ).all()
        )
    todo = plan_days(today, days_back, have, load_closed_days(), special_sessions())
    if max_days is not None:
        todo = todo[:max_days]
    log.info("price backfill: %d days to fetch, %.0f s apart", len(todo), pause_s)

    loaded = closed = rows_total = 0
    failed: list[str] = []
    note = ""
    # "No file" normally means an exchange holiday, but it is also what a block page looks like.
    # Real holidays never run three weekdays in a row, so a streak is only written down once a
    # later day loads, and a streak of three ends the run without recording anything.
    streak: list[date] = []
    fails_in_a_row = 0
    client = NseClient()
    try:
        for n, day in enumerate(todo):
            if n:
                sleep(pause_s)
            try:
                data = eod.fetch_delivery(day, client)
                if data is None:
                    streak.append(day)
                    if len(streak) >= MAX_EMPTY_STREAK:
                        note = f"stopped: no file for {len(streak)} weekdays in a row from {day}"
                        log.warning("price backfill %s", note)
                        break
                    continue
                for d in streak:
                    remember_closed_day(d)
                closed += len(streak)
                streak = []
                rows = [
                    dict(r, isin=isin_by_symbol.get(r["symbol"]))
                    for r in eod.parse_delivery(data, day).to_dicts()
                ]
                with session() as s:
                    rows_total += upsert(s, DailyBar, rows, ["symbol", "date"])
                loaded += 1
                log.info("price backfill: %s loaded (%d of %d)", day, n + 1, len(todo))
            except Exception:  # one bad day must not end a run that takes hours
                log.exception("price backfill: %s failed, moving on", day)
                failed.append(day.isoformat())
                fails_in_a_row += 1
                if fails_in_a_row >= MAX_FAILS_IN_A_ROW:  # network down or NSE refusing us
                    note = f"stopped: {fails_in_a_row} days failed in a row at {day}"
                    break
                # wait out a short outage before the next day: on 22 Nov 2026 a one-minute
                # network blip failed four days inside 30 seconds and ended a nine-hour run
                sleep(failure_pause(fails_in_a_row))
            else:
                fails_in_a_row = 0
    finally:
        client.close()
    return {
        "planned": len(todo),
        "loaded_days": loaded,
        "closed_days": closed,
        "failed_days": ",".join(failed),
        "upserted": rows_total,
        "note": note,
    }


def repair_session(day: date, file_day: date | None = None, legacy: bool = False) -> dict:
    """Load one trading day the normal backfill could not: from the delivery file NSE published
    under another day's name (Diwali Muhurat 2021: 4 Nov's data sits in the file named 5 Nov),
    or from the older CM bhavcopy when the delivery file is unreadable (8 Aug 2022 was served as
    an Excel file). The date inside the file must be `day`. Takes `day` off the closed list."""
    client = NseClient()
    try:
        if legacy:
            url = route("archives", "legacy_bhavcopy").format(
                yyyy=day.year, mon=day.strftime("%b").upper(), dd=day.strftime("%d")
            )
            data = client.get_bytes(url)
            if data is None:
                raise RuntimeError(f"no bhavcopy for {day}")
            frame = eod.parse_legacy_bhavcopy(data, day)
        else:
            name = file_day or day
            data = client.get_bytes(
                route("archives", "delivery").format(ddmmyyyy=name.strftime("%d%m%Y"))
            )
            if data is None:
                raise RuntimeError(f"no delivery file named {name}")
            inside = eod.file_day(data)
            if inside != day:
                raise RuntimeError(f"the file named {name} holds {inside}, not {day}")
            frame = eod.parse_delivery(data, day)
    finally:
        client.close()
    with session() as s:
        isin_by_symbol = dict(
            s.execute(
                select(Instrument.nse_symbol, Instrument.isin).where(
                    Instrument.nse_symbol.is_not(None)
                )
            ).all()
        )
        rows = [dict(r, isin=isin_by_symbol.get(r["symbol"])) for r in frame.to_dicts()]
        n = upsert(s, DailyBar, rows, ["symbol", "date"])
    path = closed_days_path()
    if path.exists():
        kept = [x for x in path.read_text(encoding="utf-8").split() if x != day.isoformat()]
        path.write_text("".join(f"{x}\n" for x in kept), encoding="utf-8")
    return {
        "date": day.isoformat(),
        "rows": n,
        "source": "bhavcopy" if legacy else f"file {(file_day or day).isoformat()}",
    }


def backfill_bse(
    days_back: int = 370,
    max_days: int | None = None,
    pause_s: float = 3.0,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """The same, one BSE bhavcopy per past trading day, for the companies NSE does not list.

    The days to fetch are the days NSE already has prices for, because those are the sessions
    the market was open; BSE's own no-file days then need no separate list. Only BSE-only
    companies are kept, so the file's other 3,000 rows are read and dropped.
    """
    from financial_dashboard.jobs.collect import bse_only_isins

    today = today_ist()
    with session() as s:
        sessions = set(s.scalars(select(DailyBar.date).distinct()))
        have = set(s.scalars(select(BseDailyBar.date).distinct()))
        wanted = bse_only_isins(s)
    todo = [d for d in sorted(sessions - have, reverse=True) if (today - d).days <= days_back]
    if max_days is not None:
        todo = todo[:max_days]
    log.info("bse backfill: %d days to fetch, %.0f s apart", len(todo), pause_s)

    loaded = missing = rows_total = 0
    failed: list[str] = []
    note = ""
    fails_in_a_row = 0
    client = Client(referer=bse_eod.REFERER)
    try:
        for n, day in enumerate(todo):
            if n:
                sleep(pause_s)
            try:
                data = bse_eod.fetch(day, client)
                if data is None:
                    missing += 1
                    continue
                rows = [r for r in bse_eod.parse(data, day) if r["isin"] in wanted]
                with session() as s:
                    rows_total += upsert(s, BseDailyBar, rows, ["scrip_cd", "date"])
                loaded += 1
                log.info("bse backfill: %s loaded (%d of %d)", day, n + 1, len(todo))
            except Exception:  # one bad day must not end a run that takes an hour
                log.exception("bse backfill: %s failed, moving on", day)
                failed.append(day.isoformat())
                fails_in_a_row += 1
                if fails_in_a_row >= MAX_FAILS_IN_A_ROW:
                    note = f"stopped: {fails_in_a_row} days failed in a row at {day}"
                    break
            else:
                fails_in_a_row = 0
    finally:
        client.close()
    return {
        "planned": len(todo),
        "loaded_days": loaded,
        "no_file_days": missing,
        "rows": rows_total,
        "failed_days": ",".join(failed),
        "note": note,
    }
