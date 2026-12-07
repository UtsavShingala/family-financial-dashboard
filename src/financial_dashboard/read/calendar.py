"""Upcoming board meetings (results calendar) and corporate actions."""

from datetime import timedelta

from sqlalchemy import or_, select

from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import (
    Announcement,
    BoardMeeting,
    CorporateAction,
    EventOutcome,
    ExpectedMoveRecord,
    Instrument,
)
from financial_dashboard.db.session import session

RESULT_WORDS = ("result", "financial", "quarter", "audited", "unaudited")


def is_results_meeting(purpose: str | None, description: str | None) -> bool:
    text = f"{purpose or ''} {description or ''}".lower()
    return any(w in text for w in RESULT_WORDS)


def _priced(e) -> dict | None:
    """The options market's expected move around a results meeting, if it was read."""
    if e is None:
        return None
    return {
        "move_pct": e.move_pct,
        "event_move_pct": e.event_move_pct,
        "iv_pct": e.iv_pct,
        "expiry": e.expiry.isoformat(),
    }


def display_name(stored: str | None, filed: str | None, symbol: str) -> str:
    """The company's name for a calendar row. Pure.

    About 800 NSE-only companies are on record under their symbol alone ("STEELCITY"), which put
    the symbol on the page twice; the exchange's own row then carries the real name."""
    if stored and stored.strip().upper() != symbol.upper():
        return stored
    return filed or stored or symbol


def _round(v: float | None) -> float | None:
    return round(v, 2) if v is not None else None


def _last_results(s, isins: set[str]) -> dict[str, dict]:
    """For each company, how its price moved after its most recent results filing on record:
    next session and five sessions, each next to the market's move over the same days."""
    if not isins:
        return {}
    rows = s.execute(
        select(
            Announcement.isin,
            Announcement.filed_on,
            EventOutcome.ret_1d,
            EventOutcome.mkt_1d,
            EventOutcome.ret_5d,
            EventOutcome.mkt_5d,
        )
        .join(EventOutcome, EventOutcome.announcement_id == Announcement.id)
        .where(
            Announcement.isin.in_(isins),
            Announcement.event_type == "RESULT",
            EventOutcome.ret_1d.is_not(None),
        )
        .order_by(Announcement.isin, Announcement.filed_at.desc())
    ).all()
    out: dict[str, dict] = {}
    for isin, filed, r1, m1, r5, m5 in rows:
        if isin not in out:
            out[isin] = {
                "filed_on": filed.isoformat(),
                # event_outcome stores percentages already (1.2 means +1.2%)
                "ret_1d": _round(r1),
                "mkt_1d": _round(m1),
                "ret_5d": _round(r5),
                "mkt_5d": _round(m5),
            }
    return out


def upcoming(
    days: int = 14,
    results_only: bool = False,
    isins: set[str] | None = None,
    symbols: set[str] | None = None,
) -> dict:
    """Board meetings and ex-dates in the next `days`. `isins` / `symbols` narrow it to some
    companies (NSE lists a few rows without an ISIN, so both are matched)."""
    today = today_ist()
    until = today + timedelta(days=days)
    only = isins is not None or symbols is not None
    with session() as s:
        mq = (
            select(BoardMeeting, Instrument)
            .outerjoin(Instrument, Instrument.isin == BoardMeeting.isin)
            .where(BoardMeeting.meeting_date.between(today, until))
            .order_by(BoardMeeting.meeting_date, Instrument.mcap_cr.desc().nulls_last())
        )
        if only:
            mq = mq.where(
                or_(
                    BoardMeeting.isin.in_(isins or {"-"}),
                    BoardMeeting.symbol.in_(symbols or {"-"}),
                )
            )
        rows = s.execute(mq).all()
        results_isins = {
            i.isin for m, i in rows if i and is_results_meeting(m.purpose, m.description)
        }
        last = _last_results(s, results_isins)
        priced = {
            (e.isin, e.results_date): e
            for e in s.scalars(
                select(ExpectedMoveRecord).where(
                    ExpectedMoveRecord.isin.in_(results_isins or {"-"}),
                    ExpectedMoveRecord.as_of >= today - timedelta(days=3),
                )
            )
        }
        meetings = []
        for m, i in rows:
            results = is_results_meeting(m.purpose, m.description)
            if results_only and not results:
                continue
            meetings.append(
                {
                    "meeting_date": m.meeting_date.isoformat(),
                    "days_away": (m.meeting_date - today).days,
                    "symbol": m.symbol,
                    "name": display_name(i.name if i else None, m.company, m.symbol),
                    "mcap_cr": i.mcap_cr if i else None,
                    "is_sme": i.is_sme if i else None,
                    "purpose": m.purpose,
                    "description": m.description,
                    "is_results": results,
                    "last_results": last.get(i.isin) if (results and i) else None,
                    "expected_move": _priced(priced.get((i.isin, m.meeting_date)))
                    if (results and i)
                    else None,
                }
            )
        aq = (
            select(CorporateAction, Instrument)
            .outerjoin(Instrument, Instrument.isin == CorporateAction.isin)
            .where(CorporateAction.ex_date.between(today, until))
            .order_by(CorporateAction.ex_date, Instrument.mcap_cr.desc().nulls_last())
        )
        if only:
            aq = aq.where(
                or_(
                    CorporateAction.isin.in_(isins or {"-"}),
                    CorporateAction.symbol.in_(symbols or {"-"}),
                )
            )
        actions = s.execute(aq).all()
        return {
            "from": today.isoformat(),
            "to": until.isoformat(),
            "meetings": meetings,
            "corporate_actions": [
                {
                    "ex_date": c.ex_date.isoformat(),
                    "days_away": (c.ex_date - today).days,
                    "symbol": c.symbol,
                    "name": display_name(i.name if i else None, c.company, c.symbol),
                    "mcap_cr": i.mcap_cr if i else None,
                    "subject": c.subject,
                }
                for c, i in actions
            ],
        }
