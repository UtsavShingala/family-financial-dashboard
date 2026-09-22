"""Which companies a page is about: everything, or one NSE index.

Every list page takes the same `index` argument, so "Nifty 50 only" means the same thing on
Movers, Filings and the Calendar. Membership is collected weekly into index_member; this module
is the one place that turns a key into the companies behind it.
"""

import time

from sqlalchemy import func, select

from financial_dashboard.collect.nse.indices import INDEXES
from financial_dashboard.db.models import IndexMember
from financial_dashboard.db.session import session

ALL = "all"
CACHE_S = 900

_cache: dict[str, tuple[float, object]] = {}


def is_valid(key: str | None) -> bool:
    return not key or key == ALL or key in INDEXES


def choices() -> list[dict]:
    """The pickers' options: every index we hold members for, broadest first, with its size."""
    hit = _cache.get("choices")
    if hit and time.monotonic() - hit[0] < CACHE_S:
        return hit[1]  # type: ignore[return-value]
    with session() as s:
        counts = dict(
            s.execute(
                select(IndexMember.index_key, func.count()).group_by(IndexMember.index_key)
            ).all()
        )
    out = [{"key": ALL, "label": "All listed", "count": None}]
    out += [
        {"key": k, "label": label, "count": counts[k]}
        for k, (label, _file) in INDEXES.items()
        if counts.get(k)
    ]
    _cache["choices"] = (time.monotonic(), out)
    return out


def isins(key: str | None) -> set[str] | None:
    """The ISINs in an index, or None for "no filter" — which is not the same as an empty set."""
    if not key or key == ALL:
        return None
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_S:
        return hit[1]  # type: ignore[return-value]
    with session() as s:
        found = set(s.scalars(select(IndexMember.isin).where(IndexMember.index_key == key)).all())
    _cache[key] = (time.monotonic(), found)
    return found


def symbols(key: str | None) -> set[str] | None:
    """NSE symbols in an index. The calendar matches on symbol too, because a few NSE rows
    arrive without an ISIN and would otherwise fall out of a filtered list."""
    if not key or key == ALL:
        return None
    ck = f"sym:{key}"
    hit = _cache.get(ck)
    if hit and time.monotonic() - hit[0] < CACHE_S:
        return hit[1]  # type: ignore[return-value]
    with session() as s:
        found = set(
            s.scalars(
                select(IndexMember.symbol).where(
                    IndexMember.index_key == key, IndexMember.symbol.is_not(None)
                )
            ).all()
        )
    _cache[ck] = (time.monotonic(), found)
    return found


def label(key: str | None) -> str:
    if not key or key == ALL:
        return "All listed"
    return INDEXES[key][0] if key in INDEXES else key
