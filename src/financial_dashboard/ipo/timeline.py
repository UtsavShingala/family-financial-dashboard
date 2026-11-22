"""When an IPO's allotment and listing are due, and where to check the allotment. Pure.

Under SEBI's T+3 timeline (mandatory from 1 December 2023), with T the day the issue closes:
the basis of allotment is finalised on T+1, shares reach demat accounts and blocked money is
released on T+2, and the shares list on T+3, all counted in working days. These are the
expected days; the registrar's own notice decides.
"""

from collections.abc import Callable
from datetime import date, timedelta

ALLOT_AFTER, LIST_AFTER = 1, 3


def working_days_after(day: date, n: int, is_working: Callable[[date], bool]) -> date:
    d = day
    while n:
        d += timedelta(days=1)
        if is_working(d):
            n -= 1
    return d


def expected(issue_end: date | None, is_working: Callable[[date], bool]) -> dict:
    if issue_end is None:
        return {"allotment": None, "listing": None}
    return {
        "allotment": working_days_after(issue_end, ALLOT_AFTER, is_working),
        "listing": working_days_after(issue_end, LIST_AFTER, is_working),
    }


def registrar_link(name: str | None, links: dict[str, str]) -> str | None:
    """The allotment-status page for a registrar, matched by a substring of its name."""
    low = (name or "").lower()
    for key, url in links.items():
        if key.lower() in low:
            return url
    return None
