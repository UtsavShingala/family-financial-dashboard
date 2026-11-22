"""Which ticker a company traded under on which days, from NSE's rename list.

Eternal was ZOMATO until 9 April 2025. Its price history is ETERNAL's rows from that day plus
ZOMATO's rows before it. Each name covers only its own stretch of days: the current symbol from
its rename on, each older name up to the day it was renamed, so a ticker later reused by another
company is never stitched into this one.
"""

from datetime import date

from sqlalchemy import and_, or_, select

from financial_dashboard.collect.nse.symbols import chain
from financial_dashboard.db.models import DailyBar, SymbolChange

MAX_RENAMES = 6  # no company has been renamed more often; also stops a bad loop in the data


def segments(s, symbol: str) -> list[tuple[str, date | None, date | None]]:
    """(symbol, first day, day after the last) for every name, newest first; None = open."""
    changes: list[tuple[str, str, date]] = []
    frontier = {symbol}
    for _ in range(MAX_RENAMES):
        rows = s.execute(
            select(SymbolChange.old_symbol, SymbolChange.new_symbol, SymbolChange.changed_on).where(
                SymbolChange.new_symbol.in_(frontier)
            )
        ).all()
        rows = [tuple(r) for r in rows if tuple(r) not in changes]
        if not rows:
            break
        changes.extend(rows)
        frontier = {r[0] for r in rows}
    earlier = chain(changes, symbol)  # [(old, used before), ...] newest first
    if not earlier:
        return [(symbol, None, None)]
    out = [(symbol, earlier[0][1], None)]
    for k, (old, before) in enumerate(earlier):
        start = earlier[k + 1][1] if k + 1 < len(earlier) else None
        out.append((old, start, before))
    return out


def bar_filter(s, symbol: str):
    """A WHERE clause selecting the company's rows across all its names."""
    parts = []
    for sym, start, end in segments(s, symbol):
        cond = [DailyBar.symbol == sym]
        if start is not None:
            cond.append(DailyBar.date >= start)
        if end is not None:
            cond.append(DailyBar.date < end)
        parts.append(and_(*cond))
    return or_(*parts)
