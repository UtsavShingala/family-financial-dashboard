"""What happened the last times this company filed the same kind of event.

Reads measured outcomes only, so it says nothing until outcomes exist (a few sessions after the
first events, and properly after the phase-4 backfill).
"""

from dataclasses import dataclass
from datetime import datetime
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from financial_dashboard.db.models import Announcement, EventOutcome


@dataclass(frozen=True)
class Precedent:
    n: int
    median_ret_5d: float | None
    median_vs_market_5d: float | None
    gave_back: int  # of those with a positive day-1 reaction, how many were below it by day 5


def lookup(
    s: Session, isin: str | None, event_type: str, before: datetime, limit: int = 8
) -> Precedent:
    if not isin:
        return Precedent(0, None, None, 0)
    rows = (
        s.execute(
            select(EventOutcome)
            .join(Announcement, Announcement.id == EventOutcome.announcement_id)
            .where(
                Announcement.isin == isin,
                Announcement.event_type == event_type,
                Announcement.filed_at < before,
                Announcement.revision_of.is_(None),
                EventOutcome.ret_5d.is_not(None),
            )
            .order_by(Announcement.filed_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    if not rows:
        return Precedent(0, None, None, 0)
    r5 = [o.ret_5d for o in rows]
    vs = [o.ret_5d - o.mkt_5d for o in rows if o.mkt_5d is not None]
    gave_back = sum(
        1 for o in rows if o.ret_1d is not None and o.ret_1d > 0 and o.ret_5d < o.ret_1d
    )
    return Precedent(
        len(rows), round(median(r5), 2), round(median(vs), 2) if vs else None, gave_back
    )
