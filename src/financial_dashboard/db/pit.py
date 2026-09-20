"""Point-in-time reads. The only accessor `research/` may use.

Every query here takes an `as_of` date and returns only rows whose `ingested_at` is on or before
the end of that day, so a replay sees what the system knew then, not what it learned later.
"""

from datetime import UTC, date, datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from financial_dashboard.db.models import Announcement, DailyBar, Instrument


def _cutoff(as_of: date) -> datetime:
    return datetime.combine(as_of, time.max, tzinfo=UTC)


def announcements_on(s: Session, day: date, as_of: date | None = None) -> list[Announcement]:
    stmt = select(Announcement).where(Announcement.filed_on == day)
    if as_of:
        stmt = stmt.where(Announcement.ingested_at <= _cutoff(as_of))
    return list(s.scalars(stmt))


def bars(
    s: Session, symbol: str, start: date, end: date, as_of: date | None = None
) -> list[DailyBar]:
    stmt = select(DailyBar).where(DailyBar.symbol == symbol, DailyBar.date.between(start, end))
    if as_of:
        stmt = stmt.where(DailyBar.ingested_at <= _cutoff(as_of))
    return list(s.scalars(stmt.order_by(DailyBar.date)))


def instrument(s: Session, isin: str) -> Instrument | None:
    return s.get(Instrument, isin)
