"""The IPOs page: open, upcoming and recently closed issues, and the family's applications.

Writes are here too (they are small): recording an application and marking how it ended. No bank
or UPI detail is ever stored, only what was applied for and the outcome.
"""

from datetime import date, timedelta
from functools import cache

import yaml
from sqlalchemy import select

from financial_dashboard.collect.nse.holidays import is_trading_day
from financial_dashboard.core.settings import settings
from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import Holding, IpoApplication, IpoIssue
from financial_dashboard.db.session import session
from financial_dashboard.ipo import timeline

RECENT_DAYS = 15  # closed issues stay on the page this long: allotment and listing fall inside
STATUSES = ("applied", "allotted", "not_allotted", "withdrawn")


class IpoError(ValueError):
    """An application that cannot be stored as given."""


@cache
def _links() -> dict[str, str]:
    path = settings.config_dir / "registrars.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _issue(i: IpoIssue, today: date) -> dict:
    t = timeline.expected(i.issue_end, is_trading_day)
    return {
        "symbol": i.symbol,
        "series": i.series,
        "company": i.company,
        "is_sme": i.series == "SME",
        "issue_start": i.issue_start.isoformat() if i.issue_start else None,
        "issue_end": i.issue_end.isoformat() if i.issue_end else None,
        "price_low": i.price_low,
        "price_high": i.price_high,
        "lot_size": i.lot_size,
        "min_amount": round(i.lot_size * i.price_high, 2) if i.lot_size and i.price_high else None,
        "registrar": i.registrar,
        "registrar_link": timeline.registrar_link(i.registrar, _links()),
        "subscribed_times": i.subscribed_times,
        "retail_times": i.retail_times,
        "qib_times": i.qib_times,
        "nii_times": i.nii_times,
        "status": i.status,
        "allotment_expected": t["allotment"].isoformat() if t["allotment"] else None,
        "listing_expected": t["listing"].isoformat() if t["listing"] else None,
        "allotment_due": bool(t["allotment"] and t["allotment"] <= today and i.status == "closed"),
        "updated_at": i.updated_at.isoformat(),
    }


def page() -> dict:
    today = today_ist()
    with session() as s:
        issues = list(s.scalars(select(IpoIssue).order_by(IpoIssue.issue_end)))
        apps = list(s.scalars(select(IpoApplication).order_by(IpoApplication.applied_on.desc())))
        owners = sorted(
            {o for o in s.scalars(select(Holding.owner).distinct()) if o}
            | {a.owner for a in apps if a.owner}
        )
    by_key = {(i.symbol, i.series): i for i in issues}
    recent = today - timedelta(days=RECENT_DAYS)
    return {
        "today": today.isoformat(),
        "open": [_issue(i, today) for i in issues if i.status == "open"],
        "upcoming": [_issue(i, today) for i in issues if i.status == "upcoming"],
        "closed": [
            _issue(i, today)
            for i in reversed(issues)
            if i.status == "closed" and i.issue_end and i.issue_end >= recent
        ],
        "applications": [
            {
                "id": a.id,
                "symbol": a.symbol,
                "series": a.series,
                "company": by_key[(a.symbol, a.series)].company
                if (a.symbol, a.series) in by_key
                else a.symbol,
                "owner": a.owner,
                "lots": a.lots,
                "price": a.price,
                "lot_size": by_key[(a.symbol, a.series)].lot_size
                if (a.symbol, a.series) in by_key
                else None,
                "applied_on": a.applied_on.isoformat(),
                "status": a.status,
                "allotted_shares": a.allotted_shares,
                "note": a.note,
                "issue": _issue(by_key[(a.symbol, a.series)], today)
                if (a.symbol, a.series) in by_key
                else None,
            }
            for a in apps
        ],
        "owners": owners,
        "last_refresh": max((i.updated_at for i in issues), default=None),
    }


def add_application(
    symbol: str,
    series: str,
    lots: int,
    price: float,
    applied_on: date,
    owner: str | None,
    note: str | None,
) -> int:
    if lots < 1:
        raise IpoError("at least one lot")
    if price <= 0:
        raise IpoError("the bid price must be more than zero")
    if applied_on > today_ist():
        raise IpoError("the application date is in the future")
    with session() as s:
        if s.get(IpoIssue, (symbol, series)) is None:
            raise IpoError(f"no IPO {symbol} ({series}) on record")
        row = IpoApplication(
            symbol=symbol,
            series=series,
            lots=lots,
            price=price,
            applied_on=applied_on,
            owner=(owner or "").strip()[:40] or None,
            note=(note or "").strip()[:200] or None,
            status="applied",
        )
        s.add(row)
        s.flush()
        return row.id


def set_outcome(app_id: int, status: str, allotted_shares: int | None) -> bool:
    if status not in STATUSES:
        raise IpoError(f"status must be one of {', '.join(STATUSES)}")
    with session() as s:
        a = s.get(IpoApplication, app_id)
        if a is None:
            return False
        lot = s.get(IpoIssue, (a.symbol, a.series))
        applied = a.lots * (lot.lot_size or 0) if lot else 0
        if status == "allotted":
            if not allotted_shares or allotted_shares < 1:
                raise IpoError("how many shares were allotted?")
            if applied and allotted_shares > applied:
                raise IpoError("more shares allotted than applied for")
        a.status = status
        a.allotted_shares = allotted_shares if status == "allotted" else None
        return True


def delete_application(app_id: int) -> bool:
    with session() as s:
        a = s.get(IpoApplication, app_id)
        if a is None:
            return False
        s.delete(a)
        return True
