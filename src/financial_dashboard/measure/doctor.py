"""Data doctor: automatic checks that the data can be trusted. Read-only.

Each check is a pure function from a few numbers to a Finding, so the rules are tested without a
database; `run_checks` does the queries. A check reports what it saw in plain words. "warn" means
look when convenient, "fail" means the pages may be showing something wrong.

These exist because a wrong day once got in unnoticed: on a holiday NSE re-served the previous
session's file, and four duplicate days sat in the price history until a row count looked odd.
"""

import shutil
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from statistics import median

import yaml
from sqlalchemy import func, select, text

from financial_dashboard.core.settings import settings
from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import (
    Announcement,
    BseDailyBar,
    DailyBar,
    Holding,
    Instrument,
    JobRun,
)
from financial_dashboard.db.session import session

OK, WARN, FAIL = "ok", "warn", "fail"

THIN_DAY_SHARE = 0.75  # a day with under 75% of the usual row count is suspect
NEIGHBOUR_DAYS = 20  # "usual" = the median of the 20 stored days either side
MIN_ISIN_SHARE = 0.97
# the sweep runs twice on weekdays and once at weekends, so the longest normal gap is
# Friday night to Saturday night: 24 hours
SWEEP_STALE_MINUTES = 26 * 60
BACKUP_STALE_HOURS = 36
LOW_DISK_GB = 5.0
# a session is missing before a day when over half its stocks' PREV_CLOSE is not the stored close
MISSING_SESSION_SHARE = 0.5
MIN_CONTINUITY_STOCKS = 200
CONTINUITY_SQL = """
with days as (
    select date, lag(date) over (order by date) as prev
    from (select distinct date from daily_bar) d
)
select a.date, d.prev, count(*) as n,
       sum(case when abs(a.prev_close / b.close - 1) > 0.005 then 1 else 0 end) as off
from days d
join daily_bar a on a.date = d.date
join daily_bar b on b.date = d.prev and b.symbol = a.symbol
where a.series = 'EQ' and a.prev_close > 0 and b.close > 0
group by a.date, d.prev
order by a.date
"""


@dataclass(frozen=True)
class Finding:
    check: str
    status: str
    title: str
    detail: str


def weekdays_between(after: date, upto: date) -> list[date]:
    out, d = [], after + timedelta(days=1)
    while d <= upto:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def check_prices_fresh(last_day: date | None, today: date, closed: set[date]) -> Finding:
    title = "Prices are up to date"
    if last_day is None:
        return Finding("prices_fresh", FAIL, title, "There are no prices in the database at all.")
    # today's file lands in the evening, so today is never counted as missing
    missing = [d for d in weekdays_between(last_day, today - timedelta(days=1)) if d not in closed]
    if not missing:
        return Finding("prices_fresh", OK, title, f"Latest prices are from {last_day:%d %b %Y}.")
    status = WARN if len(missing) == 1 else FAIL
    days = ", ".join(f"{d:%d %b}" for d in missing[:5])
    return Finding(
        "prices_fresh",
        status,
        title,
        f"Latest prices are from {last_day:%d %b %Y}. Missing {len(missing)} trading "
        f"day{'s' if len(missing) > 1 else ''}: {days}. A market holiday not yet on record also "
        "shows up here.",
    )


def check_day_sizes(rows_by_day: dict[date, int]) -> Finding:
    """A day is short against the days around it, not against the whole record: the market had
    about 2,000 stocks a day in 2020 and 3,400 in 2026, so a long history would otherwise make
    every old day look thin."""
    title = "Every trading day has a full set of stocks"
    if len(rows_by_day) < 5:
        return Finding("day_sizes", OK, title, "Not enough days on record to compare yet.")
    days = sorted(rows_by_day)
    counts = [rows_by_day[d] for d in days]
    thin = {}
    for i, d in enumerate(days):
        # short against the days before it AND the days after it: a step in the market's size
        # between two periods is not a short day on either side of the step
        sides = [
            side
            for side in (
                counts[max(0, i - NEIGHBOUR_DAYS) : i],
                counts[i + 1 : i + 1 + NEIGHBOUR_DAYS],
            )
            if side
        ]
        if sides and all(counts[i] < median(side) * THIN_DAY_SHARE for side in sides):
            thin[d] = counts[i]
    usual = median(counts[-NEIGHBOUR_DAYS:])
    if not thin:
        return Finding(
            "day_sizes",
            OK,
            title,
            f"About {usual:,.0f} stocks per day lately, across {len(rows_by_day)} days.",
        )
    listed = ", ".join(f"{d:%d %b %Y} ({n:,})" for d, n in sorted(thin.items())[:5])
    return Finding(
        "day_sizes",
        WARN,
        title,
        f"{len(thin)} day(s) hold far fewer stocks than the days around them: {listed}.",
    )


def check_duplicate_days(fingerprints: list[tuple[date, float, float]]) -> Finding:
    """`fingerprints` = (day, total volume, sum of closes), ascending. Two sessions never match."""
    title = "No day is a copy of the day before"
    copies = [
        b[0]
        for a, b in zip(fingerprints, fingerprints[1:], strict=False)
        if a[1] == b[1] and a[2] == b[2]
    ]
    if not copies:
        return Finding(
            "duplicate_days", OK, title, f"Checked {len(fingerprints)} days, all different."
        )
    days = ", ".join(f"{d:%d %b %Y}" for d in copies[:5])
    return Finding(
        "duplicate_days",
        FAIL,
        title,
        f"{len(copies)} day(s) hold exactly the previous session's data: {days}. "
        "They were probably market holidays and should be removed.",
    )


def check_missing_sessions(continuity: list[tuple[date, date, int, int]]) -> Finding:
    """`continuity` = (day, previous stored day, stocks compared, stocks whose PREV_CLOSE is not
    the previous stored close). On a normal day only the few stocks with a split or bonus that
    day differ. When most differ, NSE held a session in between that we never fetched (a Budget
    Sunday, a weekend Muhurat), and its whole move is missing from every chained return."""
    title = "No trading session is missing between stored days"
    gaps = [
        (day, prev)
        for day, prev, n, off in continuity
        if n >= MIN_CONTINUITY_STOCKS and off / n > MISSING_SESSION_SHARE
    ]
    if not gaps:
        return Finding(
            "missing_sessions",
            OK,
            title,
            f"Checked {len(continuity)} days: each one follows on from the day stored before it.",
        )
    where = ", ".join(f"between {p:%d %b %Y} and {d:%d %b %Y}" for d, p in gaps[:5])
    return Finding(
        "missing_sessions",
        WARN,
        title,
        f"{len(gaps)} gap(s): {where}. NSE traded on a day we do not have, probably a weekend "
        "session. Add it to config/special_sessions.yaml and run backfill-prices.",
    )


def check_impossible_prices(bad: int, checked: int) -> Finding:
    title = "Prices make sense"
    if bad == 0:
        return Finding(
            "impossible_prices", OK, title, f"{checked:,} recent rows checked, none impossible."
        )
    return Finding(
        "impossible_prices",
        WARN if bad < 20 else FAIL,
        title,
        f"{bad:,} of {checked:,} recent rows have a zero price, a high below the low, "
        "or a close outside the day's range.",
    )


def check_isin_coverage(with_isin: int, total: int) -> Finding:
    title = "Filings are matched to a company"
    if total == 0:
        return Finding("isin_coverage", WARN, title, "No filings in the last 7 days.")
    share = with_isin / total
    detail = f"{share:.1%} of {total:,} filings in the last 7 days are matched."
    if share < MIN_ISIN_SHARE:
        return Finding("isin_coverage", WARN, title, detail + " Unmatched ones are invisible.")
    return Finding("isin_coverage", OK, title, detail + " The rest are mostly REITs and InvITs.")


def bse_refusal(message: str | None) -> bool:
    """A run that failed only because BSE refuses this machine (see jobs/bse_gate.py). Pure."""
    m = message or ""
    return "BSE answered nothing" in m or ("bseindia.com" in m and "403" in m)


def check_jobs(latest: list[dict], now: datetime) -> Finding:
    """`latest` = newest run per job: {job, ok, finished_at, started_at, message}."""
    title = "Collectors are running"
    # the doctor's own last verdict is left out, or one failure would keep it failing for ever;
    # so is a BSE refusal, which the BSE cool-down counts as a skip (a monthly job that last ran
    # before the cool-down existed would otherwise keep the banner red for weeks)
    failed = [
        r
        for r in latest
        if r["ok"] is False and r["job"] != "doctor" and not bse_refusal(r["message"])
    ]
    # filings arrive from NSE (main) and BSE (complement): the newer of the two sweeps counts
    sweeps = [
        r.get("finished_at") or r.get("started_at")
        for r in latest
        if r["job"] in ("nse_sweep", "bse_sweep")
    ]
    sweep_at = max((t for t in sweeps if t), default=None)
    age = (now - sweep_at).total_seconds() / 60 if sweep_at else None
    if failed:
        names = ", ".join(f"{r['job']} ({(r['message'] or 'no message')[:80]})" for r in failed[:4])
        return Finding("jobs", FAIL, title, f"Last run failed for: {names}.")
    if age is None:
        return Finding("jobs", FAIL, title, "The filing sweep has never run.")
    if age > SWEEP_STALE_MINUTES:
        hours = age / 60
        ago = f"{hours:.1f} hours" if hours >= 1.5 else f"{age:.0f} minutes"
        return Finding(
            "jobs",
            WARN,
            title,
            f"The filing sweep last ran {ago} ago. The scheduler may not be running "
            "(it starts when you log in to Windows).",
        )
    ago = f"{age / 60:.1f} hours" if age >= 90 else f"{age:.0f} min"
    return Finding(
        "jobs", OK, title, f"All {len(latest)} jobs ran cleanly; filings swept {ago} ago."
    )


def check_backup(newest_age_hours: float | None, second_copy: bool) -> Finding:
    title = "The database is backed up"
    if newest_age_hours is None:
        return Finding("backup", FAIL, title, "There is no backup at all.")
    when = f"Newest backup is {newest_age_hours:.0f} hours old."
    if newest_age_hours > BACKUP_STALE_HOURS:
        return Finding("backup", WARN, title, when + " It should be made every night.")
    if not second_copy:
        return Finding(
            "backup",
            WARN,
            title,
            when + " It sits on the same disk as the database: set BACKUP_COPY_DIR to an external "
            "drive or a synced folder so a dead disk does not take both.",
        )
    return Finding("backup", OK, title, when + " A second copy is kept elsewhere.")


def check_holdings_priced(stale: list[str], held: int) -> Finding:
    title = "Every holding has a recent price"
    if not stale:
        return Finding("holdings_priced", OK, title, f"All {held} holdings are priced.")
    return Finding(
        "holdings_priced",
        WARN,
        title,
        f"No recent price on either exchange for: {', '.join(stale[:8])}. "
        "They are left out of value and profit.",
    )


def check_disk(free_gb: float) -> Finding:
    title = "Enough disk space"
    detail = f"{free_gb:.0f} GB free on the data drive."
    return Finding("disk", WARN if free_gb < LOW_DISK_GB else OK, title, detail)


def scheduled_jobs() -> set[str]:
    """Job names in config/schedules.yaml. Only these count for "collectors are running": a job
    taken off the schedule (the BSE figures job, 22 Nov 2026) would otherwise show its last
    failure for ever, and a one-off manual run is not a collector."""
    path = settings.config_dir / "schedules.yaml"
    jobs = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("jobs") or {}
    return {spec["job"] for spec in jobs.values() if isinstance(spec, dict) and spec.get("job")}


def _closed_days() -> set[date]:
    path = settings.data_dir / "eod" / "closed_days.txt"
    if not path.exists():
        return set()
    return {date.fromisoformat(x) for x in path.read_text(encoding="utf-8").split()}


def run_checks() -> list[Finding]:
    today = today_ist()
    recent = today - timedelta(days=45)
    with session() as s:
        last_day = s.scalar(select(func.max(DailyBar.date)))
        per_day = s.execute(
            select(DailyBar.date, func.count(), func.sum(DailyBar.volume), func.sum(DailyBar.close))
            .group_by(DailyBar.date)
            .order_by(DailyBar.date)
        ).all()
        checked = s.scalar(select(func.count()).where(DailyBar.date >= recent)) or 0
        bad = s.scalar(
            text(
                "select count(*) from daily_bar where date >= :d and close is not null and ("
                "close <= 0 or (high is not null and low is not null and high < low) or "
                "(high is not null and close > high * 1.001) or "
                "(low is not null and close < low * 0.999))"
            ),
            {"d": recent},
        )
        continuity = [tuple(r) for r in s.execute(text(CONTINUITY_SQL)).all()]
        week = today - timedelta(days=7)
        total = s.scalar(select(func.count()).where(Announcement.filed_on >= week)) or 0
        with_isin = (
            s.scalar(
                select(func.count()).where(
                    Announcement.filed_on >= week, Announcement.isin.is_not(None)
                )
            )
            or 0
        )
        newest = select(JobRun.job, func.max(JobRun.id).label("id")).group_by(JobRun.job).subquery()
        runs = s.scalars(select(JobRun).join(newest, JobRun.id == newest.c.id)).all()
        latest = [
            {
                "job": r.job,
                "ok": r.ok,
                "finished_at": r.finished_at,
                "started_at": r.started_at,
                "message": r.message,
            }
            for r in runs
        ]
        held = s.execute(
            select(Instrument.isin, Instrument.nse_symbol, Instrument.name)
            .join(Holding, Holding.isin == Instrument.isin)
            .distinct()
        ).all()
        fresh_from = (last_day or today) - timedelta(days=7)
        priced = set(
            s.scalars(
                select(DailyBar.symbol)
                .where(
                    DailyBar.symbol.in_([h.nse_symbol for h in held if h.nse_symbol]),
                    DailyBar.date >= fresh_from,
                )
                .distinct()
            )
        )
        # a company NSE does not list is priced from BSE instead, and counts as priced here
        priced_bse = set(
            s.scalars(
                select(BseDailyBar.isin)
                .where(
                    BseDailyBar.isin.in_([h.isin for h in held]),
                    BseDailyBar.date >= fresh_from,
                )
                .distinct()
            )
        )

    dumps = sorted((settings.data_dir / "backup").glob("*.dump"), key=lambda p: p.stat().st_mtime)
    age = (datetime.now().timestamp() - dumps[-1].stat().st_mtime) / 3600 if dumps else None
    stale = [
        h.nse_symbol or h.name
        for h in held
        if h.nse_symbol not in priced and h.isin not in priced_bse
    ]

    return [
        check_jobs([r for r in latest if r["job"] in scheduled_jobs()], datetime.now(UTC)),
        check_prices_fresh(last_day, today, _closed_days()),
        check_duplicate_days([(d, float(v or 0), float(c or 0)) for d, _, v, c in per_day]),
        check_day_sizes({d: n for d, n, _, _ in per_day}),
        check_missing_sessions(continuity),
        check_impossible_prices(bad or 0, checked),
        check_isin_coverage(with_isin, total),
        check_holdings_priced(stale, len(held)),
        check_backup(age, bool(settings.backup_copy_dir)),
        check_disk(shutil.disk_usage(settings.data_dir).free / 1e9),
    ]


def summary(findings: list[Finding]) -> dict:
    counts = {s: sum(1 for f in findings if f.status == s) for s in (OK, WARN, FAIL)}
    worst = FAIL if counts[FAIL] else WARN if counts[WARN] else OK
    return {"status": worst, **counts, "findings": [asdict(f) for f in findings]}


def run() -> dict:
    """The scheduled job: the counts land in job_run, and any failure makes the job fail."""
    result = summary(run_checks())
    if result["status"] == FAIL:
        bad = "; ".join(f["title"] for f in result["findings"] if f["status"] == FAIL)
        raise RuntimeError(f"data checks failed: {bad}")
    return {k: result[k] for k in ("status", OK, WARN, FAIL)}
