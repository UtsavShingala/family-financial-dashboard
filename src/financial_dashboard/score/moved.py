"""'Has it already moved?' — the stock's move since the filing, against the whole market's.

Reaction day = the first session that could trade on the news: the filing day if it was filed
before the close of a trading day, otherwise the next trading day. The reference price is the
close of the session before the reaction day. The market yardstick is the median move of every
EQ-series stock over the same two dates (an equal-weight market proxy available from day one;
Nifty 500 replaces it once the index series is collected).
"""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import date, datetime
from statistics import median

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from financial_dashboard.core.time import IST, MARKET_CLOSE
from financial_dashboard.db.models import DailyBar


@dataclass(frozen=True)
class Move:
    reaction_day: date
    ref_day: date
    last_day: date
    sessions: int  # trading sessions from the reaction day to the last bar, inclusive
    stock_pct: float
    market_pct: float | None

    @property
    def vs_market_pct(self) -> float | None:
        return None if self.market_pct is None else round(self.stock_pct - self.market_pct, 2)


def to_ist(ts: datetime) -> datetime:
    """SQLite hands back naive IST wall time; Postgres hands back an aware datetime."""
    return ts.replace(tzinfo=IST) if ts.tzinfo is None else ts.astimezone(IST)


def reaction_day(filed_at: datetime, trading_days: list[date]) -> date | None:
    """`trading_days` sorted ascending. None when the reaction session has not happened yet."""
    ts = to_ist(filed_at)
    d, t = ts.date(), ts.time()
    i = bisect_left(trading_days, d)
    if i < len(trading_days) and trading_days[i] == d and t <= MARKET_CLOSE:
        return d
    j = bisect_right(trading_days, d)
    return trading_days[j] if j < len(trading_days) else None


def trading_days(s: Session) -> list[date]:
    """Every session on record, oldest first. Hops from one date to the next through the date
    index, instead of reading millions of rows to find 1,700 different dates."""
    days = select(func.min(DailyBar.date).label("d")).cte("days", recursive=True)
    later = select(func.min(DailyBar.date)).where(DailyBar.date > days.c.d).scalar_subquery()
    days = days.union_all(select(later).where(days.c.d.is_not(None)))
    return list(s.scalars(select(days.c.d).where(days.c.d.is_not(None)).order_by(days.c.d)))


class MoveCalculator:
    """Loads what it needs once per request; cheap to reuse across many events."""

    def __init__(self, s: Session) -> None:
        self._s = s
        self.trading_days: list[date] = trading_days(s)
        self._market: dict[tuple[date, date], float | None] = {}
        self._closes: dict[date, dict[str, float]] = {}

    def _day_closes(self, d: date) -> dict[str, float]:
        if d not in self._closes:
            rows = self._s.execute(
                select(DailyBar.symbol, DailyBar.close).where(
                    DailyBar.date == d, DailyBar.series == "EQ", DailyBar.close.is_not(None)
                )
            ).all()
            self._closes[d] = {sym: c for sym, c in rows if c and c > 0}
        return self._closes[d]

    def market_pct(self, ref: date, last: date) -> float | None:
        key = (ref, last)
        if key not in self._market:
            a, b = self._day_closes(ref), self._day_closes(last)
            moves = [(b[s] / a[s] - 1) * 100 for s in a.keys() & b.keys()]
            self._market[key] = round(median(moves), 2) if len(moves) >= 50 else None
        return self._market[key]

    def move(self, symbol: str | None, filed_at: datetime, upto: date | None = None) -> Move | None:
        if not symbol or not self.trading_days:
            return None
        rday = reaction_day(filed_at, self.trading_days)
        if rday is None:
            return None
        i = bisect_left(self.trading_days, rday)
        if i == 0:
            return None  # no session before the reaction day in our data
        ref = self.trading_days[i - 1]
        days = [d for d in self.trading_days[i:] if upto is None or d <= upto]
        if not days:
            return None
        last = days[-1]
        a, b = self._day_closes(ref).get(symbol), self._day_closes(last).get(symbol)
        if not a or not b:
            return None
        return Move(
            rday, ref, last, len(days), round((b / a - 1) * 100, 2), self.market_pct(ref, last)
        )


__all__ = ["Move", "MoveCalculator", "reaction_day", "to_ist"]
