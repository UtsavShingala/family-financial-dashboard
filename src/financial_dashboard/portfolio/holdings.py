"""Holdings: the writes, and the arithmetic that turns purchase lots into positions.

The arithmetic is pure so it can be tested without a database. A position with no price (the
company is not on NSE) keeps its cost but is left out of value and profit, never counted as zero.
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import delete as sql_delete
from sqlalchemy import select

from financial_dashboard.db.models import Holding, Instrument, Sale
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
    split_adjusted_to: date | None = None  # splits up to here are already in qty and price
    entered_on: date | None = None  # the day it was typed in: later splits cannot be in qty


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


def _check_sales_covered(s, isins: set[str]) -> None:
    """After a change in session `s` (flushed, not committed): every recorded sale of these
    companies must still be covered by purchases. Raises HoldingError, which rolls it back."""
    from financial_dashboard.portfolio import ledger

    s.flush()
    lots = [
        Lot(h.id, h.isin, h.qty, h.buy_price, h.owner, h.buy_date)
        for h in s.scalars(select(Holding).where(Holding.isin.in_(isins)))
    ]
    sales = [
        ledger.Sale(x.id, x.isin, x.qty, x.price, x.sold_on, x.owner)
        for x in s.scalars(select(Sale).where(Sale.isin.in_(isins)))
    ]
    try:
        ledger.apply_sales(lots, sales)
    except ledger.LedgerError as e:
        raise HoldingError(
            "a recorded sale would sell more shares than were bought; change the sale first"
        ) from e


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
        _check_sales_covered(s, {h.isin})
        return True


@dataclass(frozen=True)
class NewLot:
    isin: str
    qty: float
    buy_price: float
    buy_date: date | None = None


def import_lots(
    lots: list[NewLot],
    owner: str | None,
    replace: bool,
    note: str | None,
    adjusted_to: date | None = None,
) -> dict:
    """Save imported purchases in one transaction: all of them, or none if one is invalid.

    `replace` first removes the purchases tagged with the same owner (untagged ones when owner
    is empty), so re-importing a fresh export does not count every holding twice."""
    if not lots:
        raise HoldingError("nothing to import")
    tag = (owner or "").strip()[:40] or None
    # a broker's export shows today's shares, so splits up to `adjusted_to` are already in it
    rows = [
        _clean(x.qty, x.buy_price, tag, note)
        | {"isin": x.isin, "buy_date": x.buy_date, "split_adjusted_to": adjusted_to}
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
        _check_sales_covered(s, {x.isin for x in lots} | set(s.scalars(select(Sale.isin))))
    return {"added": len(rows), "removed": removed}


def add_sale(
    isin: str,
    qty: float,
    price: float,
    sold_on: date,
    today: date,
    owner: str | None = None,
    note: str | None = None,
) -> int:
    """Record a sale, after checking that this owner held enough shares to sell."""
    from financial_dashboard.portfolio import ledger  # ledger builds on Lot, defined above

    fields = _clean(qty, price, owner, note)
    if sold_on > today:
        raise HoldingError("the sale date is in the future")
    with session() as s:
        lots = [
            Lot(h.id, h.isin, h.qty, h.buy_price, h.owner, h.buy_date)
            for h in s.scalars(select(Holding).where(Holding.isin == isin))
        ]
        sales = [
            ledger.Sale(x.id, x.isin, x.qty, x.price, x.sold_on, x.owner)
            for x in s.scalars(select(Sale).where(Sale.isin == isin))
        ]
        new = ledger.Sale(0, isin, fields["qty"], fields["buy_price"], sold_on, fields["owner"])
        try:
            ledger.apply_sales(lots, [*sales, new])
        except ledger.LedgerError as e:
            who = fields["owner"] or "the untagged purchases"
            raise HoldingError(f"{who} did not hold enough shares to sell {qty:g}") from e
        row = Sale(
            isin=isin,
            owner=fields["owner"],
            qty=fields["qty"],
            price=fields["buy_price"],
            sold_on=sold_on,
            note=fields["note"],
        )
        s.add(row)
        s.flush()
        return row.id


def delete_sale(sale_id: int) -> bool:
    with session() as s:
        row = s.get(Sale, sale_id)
        if row is None:
            return False
        s.delete(row)
        return True


def apply_split(holding_id: int, factor: float, through: date) -> bool:
    """Bring one purchase into today's share terms: factor times the shares at 1/factor the
    price, so the money paid stays the same. `through` is the last split it now includes."""
    if not factor or factor <= 0:
        raise HoldingError("not a valid split")
    with session() as s:
        h = s.get(Holding, holding_id)
        if h is None:
            return False
        h.qty = h.qty * factor
        h.buy_price = h.buy_price / factor
        h.split_adjusted_to = through
        _check_sales_covered(s, {h.isin})
        return True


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
        _check_sales_covered(s, {h.isin})
        return True
