"""Forward returns for every scored event, from daily bars. The credibility table.

Returns are measured from the close before the reaction day (see score/moved.py):
ret_1d = close of the reaction day, ret_5d / ret_20d = close 4 / 19 sessions later.
A row is written as soon as ret_1d exists and completed as later sessions arrive.
"""

import logging
from bisect import bisect_left
from datetime import UTC, datetime

from sqlalchemy import select

from financial_dashboard.db.models import Announcement, EventOutcome, Instrument
from financial_dashboard.db.session import session, upsert
from financial_dashboard.score.moved import MoveCalculator, reaction_day

log = logging.getLogger(__name__)

HORIZONS = {"1d": 0, "5d": 4, "20d": 19}  # sessions after the reaction day


def compute(lookback_days: int = 45, limit: int = 20000) -> dict:
    """Fill or complete outcomes for events whose 20-day window is still open. The history fill
    passes a long lookback and a high limit, to measure every older filing once."""
    now = datetime.now(UTC)
    with session() as s:
        calc = MoveCalculator(s)
        days = calc.trading_days
        if len(days) < 2:
            return {"upserted": 0, "note": "not enough price days yet"}
        done_20 = set(
            s.scalars(select(EventOutcome.announcement_id).where(EventOutcome.ret_20d.is_not(None)))
        )
        q = (
            select(Announcement, Instrument.nse_symbol)
            .join(Instrument, Instrument.isin == Announcement.isin)
            .where(Announcement.event_type.is_not(None), Instrument.nse_symbol.is_not(None))
            .order_by(Announcement.filed_at.desc())
            .limit(limit)
        )
        rows = []
        for a, symbol in s.execute(q):
            if a.id in done_20:
                continue
            rday = reaction_day(a.filed_at, days)
            if rday is None:
                continue
            i = bisect_left(days, rday)
            if i == 0 or (days[-1] - rday).days > lookback_days + 40:
                continue
            ref = days[i - 1]
            ref_close = calc._day_closes(ref).get(symbol)
            if not ref_close:
                continue
            rec = {
                "announcement_id": a.id,
                "symbol": symbol,
                "reaction_day": rday,
                "ref_day": ref,
                "ref_close": ref_close,
                "computed_at": now,
            }
            have_any = False
            for name, offset in HORIZONS.items():
                ret = mkt = None
                if i + offset < len(days):
                    d = days[i + offset]
                    c = calc._day_closes(d).get(symbol)
                    if c:
                        ret = round((c / ref_close - 1) * 100, 3)
                        mkt = calc.market_pct(ref, d)
                        have_any = True
                rec[f"ret_{name}"], rec[f"mkt_{name}"] = ret, mkt
            if have_any:
                rows.append(rec)
        n = upsert(s, EventOutcome, rows, ["announcement_id"])
    log.info("outcomes: %d rows", n)
    return {"upserted": n, "price_days": len(days)}
