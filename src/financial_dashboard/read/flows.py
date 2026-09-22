"""What the institutions did: the last day, and the run of days behind it.

Foreign and domestic institutions are the two largest forces in the Indian market, and they very
often pull against each other. One day's number says little; the run of days is the story, so
the totals over the last week and month of sessions are given beside it.

The history starts the day collection started, because NSE serves only the latest day.
"""

from datetime import date

from sqlalchemy import select

from financial_dashboard.db.models import MarketFlow
from financial_dashboard.db.session import session

CATEGORIES = ("FII", "DII")
RECENT_SESSIONS = 20


def _sum(rows: list[MarketFlow], category: str, days: list[date], n: int) -> float | None:
    """Net over the last n sessions we have, or None when there are not that many yet."""
    if len(days) < n:
        return None
    window = set(days[-n:])
    return round(sum(r.net_cr or 0 for r in rows if r.category == category and r.date in window), 2)


def flows(sessions: int = RECENT_SESSIONS) -> dict:
    with session() as s:
        days = [
            d
            for (d,) in s.execute(
                select(MarketFlow.date).distinct().order_by(MarketFlow.date.desc()).limit(sessions)
            ).all()
        ][::-1]
        rows = (
            list(s.scalars(select(MarketFlow).where(MarketFlow.date.in_(days))).all())
            if days
            else []
        )

    if not days:
        return {"as_of": None, "sessions": 0, "latest": {}, "net_5d": {}, "net_20d": {}, "days": []}

    last = days[-1]
    latest = {
        r.category: {"buy_cr": r.buy_cr, "sell_cr": r.sell_cr, "net_cr": r.net_cr}
        for r in rows
        if r.date == last
    }
    by_day = {
        d.isoformat(): {
            c: next((r.net_cr for r in rows if r.date == d and r.category == c), None)
            for c in CATEGORIES
        }
        for d in days
    }
    return {
        "as_of": last.isoformat(),
        "sessions": len(days),
        "latest": latest,
        "net_5d": {c: _sum(rows, c, days, 5) for c in CATEGORIES},
        "net_20d": {c: _sum(rows, c, days, 20) for c in CATEGORIES},
        "days": [{"date": d, **v} for d, v in by_day.items()],
    }
