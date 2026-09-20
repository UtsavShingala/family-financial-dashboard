"""Upcoming board meetings (results calendar) and corporate actions."""

from datetime import timedelta

from sqlalchemy import select

from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import BoardMeeting, CorporateAction, Instrument
from financial_dashboard.db.session import session

RESULT_WORDS = ("result", "financial", "quarter", "audited", "unaudited")


def is_results_meeting(purpose: str | None, description: str | None) -> bool:
    text = f"{purpose or ''} {description or ''}".lower()
    return any(w in text for w in RESULT_WORDS)


def upcoming(days: int = 14, results_only: bool = False) -> dict:
    today = today_ist()
    until = today + timedelta(days=days)
    with session() as s:
        rows = s.execute(
            select(BoardMeeting, Instrument)
            .outerjoin(Instrument, Instrument.isin == BoardMeeting.isin)
            .where(BoardMeeting.meeting_date.between(today, until))
            .order_by(BoardMeeting.meeting_date, Instrument.mcap_cr.desc().nulls_last())
        ).all()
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
                    "name": (i.name if i else m.company) or m.symbol,
                    "mcap_cr": i.mcap_cr if i else None,
                    "is_sme": i.is_sme if i else None,
                    "purpose": m.purpose,
                    "description": m.description,
                    "is_results": results,
                }
            )
        actions = s.execute(
            select(CorporateAction, Instrument)
            .outerjoin(Instrument, Instrument.isin == CorporateAction.isin)
            .where(CorporateAction.ex_date.between(today, until))
            .order_by(CorporateAction.ex_date, Instrument.mcap_cr.desc().nulls_last())
        ).all()
        return {
            "from": today.isoformat(),
            "to": until.isoformat(),
            "meetings": meetings,
            "corporate_actions": [
                {
                    "ex_date": c.ex_date.isoformat(),
                    "days_away": (c.ex_date - today).days,
                    "symbol": c.symbol,
                    "name": (i.name if i else c.company) or c.symbol,
                    "mcap_cr": i.mcap_cr if i else None,
                    "subject": c.subject,
                }
                for c, i in actions
            ],
        }
