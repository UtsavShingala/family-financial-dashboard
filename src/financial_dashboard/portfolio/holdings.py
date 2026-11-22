"""Holdings: the writes, and the arithmetic that turns purchase lots into positions.

The arithmetic is pure so it can be tested without a database. A position with no price (the
company is not on NSE) keeps its cost but is left out of value and profit, never counted as zero.
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import delete as sql_delete
from sqlalchemy import select

from financial_dashboard.db.models import Holding, Instrument
from financial_dashboard.db.session import session


class HoldingError(ValueError):
    """A holding the user sent cannot be stored as given."""


@dataclass(frozen=True)
class Lot:
    id: int
    isin: str
    qty: float
    buy_price: float
    owner: str | None = None
    buy_date: date | None = None
    note: str | None = None


@dataclass(frozen=True)
class Quote:
    close: float
    prev_close: float | None
    as_of: date


def _pct(part: float, whole: float) -> float | None:
    return round(part / whole * 100, 2) if whole else None


def position(lots: list[Lot], quote: Quote | None) -> dict:
    """All lots of one company as one line, at the average buy price."""
    qty = sum(lot.qty for lot in lots)
    invested = sum(lot.qty * lot.buy_price for lot in lots)
    out = {
        "qty": qty,
        "avg_price": round(invested / qty, 2) if qty else None,
        "invested": round(invested, 2),
        "close": None,
        "price_date": None,
        "value": None,
        "pnl": None,
        "pnl_pct": None,
        "day_change": None,
        "day_change_pct": None,
    }
    if quote is None:
        return out
    value = qty * quote.close
    out.update(
        close=quote.close,
        price_date=quote.as_of.isoformat(),
        value=round(value, 2),
        pnl=round(value - invested, 2),
        pnl_pct=_pct(value - invested, invested),
    )
    if quote.prev_close:
        out["day_change"] = round(qty * (quote.close - quote.prev_close), 2)
        out["day_change_pct"] = _pct(quote.close - quote.prev_close, quote.prev_close)
    return out


def totals(positions: list[dict]) -> dict:
    """Portfolio totals. Value and profit cover priced positions only; the rest is kept apart."""
    priced = [p for p in positions if p["value"] is not None]
    invested_priced = sum(p["invested"] for p in priced)
    value = sum(p["value"] for p in priced)
    day = sum(p["day_change"] or 0 for p in priced)
    return {
        "positions": len(positions),
        "invested": round(sum(p["invested"] for p in positions), 2),
        "value": round(value, 2),
        "pnl": round(value - invested_priced, 2),
        "pnl_pct": _pct(value - invested_priced, invested_priced),
        "day_change": round(day, 2),
        "day_change_pct": _pct(day, value - day),
        "unpriced_positions": len(positions) - len(priced),
        "unpriced_invested": round(sum(p["invested"] for p in positions if p["value"] is None), 2),
    }


def add_weights(positions: list[dict]) -> None:
    """Each priced position's share of the portfolio's current value, in %."""
    total = sum(p["value"] for p in positions if p["value"] is not None)
    for p in positions:
        p["weight_pct"] = _pct(p["value"], total) if p["value"] is not None else None


def _clean(qty: float, buy_price: float, owner: str | None, note: str | None) -> dict:
    if not qty or qty <= 0:
        raise HoldingError("quantity must be more than zero")
    if buy_price is None or buy_price <= 0:
        raise HoldingError("buy price must be more than zero")
    return {
        "qty": float(qty),
        "buy_price": float(buy_price),
        "owner": (owner or "").strip()[:40] or None,
        "note": (note or "").strip()[:200] or None,
    }


def add(
    isin: str,
    qty: float,
    buy_price: float,
    buy_date: date | None = None,
    owner: str | None = None,
    note: str | None = None,
) -> int:
    fields = _clean(qty, buy_price, owner, note)
    with session() as s:
        if s.get(Instrument, isin) is None:
            raise HoldingError(f"no company with ISIN {isin}")
        h = Holding(isin=isin, buy_date=buy_date, **fields)
        s.add(h)
        s.flush()
        return h.id


def update(
    holding_id: int,
    qty: float,
    buy_price: float,
    buy_date: date | None = None,
    owner: str | None = None,
    note: str | None = None,
) -> bool:
    fields = _clean(qty, buy_price, owner, note)
    with session() as s:
        h = s.get(Holding, holding_id)
        if h is None:
            return False
        for k, v in {**fields, "buy_date": buy_date}.items():
            setattr(h, k, v)
        return True


@dataclass(frozen=True)
class NewLot:
    isin: str
    qty: float
    buy_price: float
    buy_date: date | None = None


def import_lots(lots: list[NewLot], owner: str | None, replace: bool, note: str | None) -> dict:
    """Save imported purchases in one transaction: all of them, or none if one is invalid.

    `replace` first removes the purchases tagged with the same owner (untagged ones when owner
    is empty), so re-importing a fresh export does not count every holding twice."""
    if not lots:
        raise HoldingError("nothing to import")
    tag = (owner or "").strip()[:40] or None
    rows = [
        _clean(x.qty, x.buy_price, tag, note) | {"isin": x.isin, "buy_date": x.buy_date}
        for x in lots
    ]
    with session() as s:
        known = set(
            s.scalars(select(Instrument.isin).where(Instrument.isin.in_({x.isin for x in lots})))
        )
        unknown = sorted({x.isin for x in lots} - known)
        if unknown:
            raise HoldingError(f"no company with ISIN {unknown[0]}")
        removed = 0
        if replace:
            same = Holding.owner.is_(None) if tag is None else Holding.owner == tag
            removed = s.execute(sql_delete(Holding).where(same)).rowcount or 0
        s.add_all(Holding(**r) for r in rows)
    return {"added": len(rows), "removed": removed}


def check_dates(dates: dict[int, date | None], today: date) -> None:
    """Pure: a buy date cannot be in the future."""
    late = [i for i, d in dates.items() if d is not None and d > today]
    if late:
        raise HoldingError(f"a buy date is in the future (purchase {late[0]})")


def set_dates(dates: dict[int, date | None], today: date) -> int:
    """Set the buy date of many purchases in one go, touching nothing else. None clears a date.
    All or nothing: an unknown purchase or a future date changes none of them."""
    check_dates(dates, today)
    with session() as s:
        rows = {h.id: h for h in s.query(Holding).filter(Holding.id.in_(list(dates)))}
        missing = sorted(set(dates) - set(rows))
        if missing:
            raise HoldingError(f"no such purchase: {missing[0]}")
        for i, d in dates.items():
            rows[i].buy_date = d
    return len(dates)


def delete(holding_id: int) -> bool:
    with session() as s:
        h = s.get(Holding, holding_id)
        if h is None:
            return False
        s.delete(h)
        return True
