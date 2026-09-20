"""The portfolio page: every holding priced at the last close, one line per company."""

from sqlalchemy import select

from financial_dashboard.db.models import DailyBar, Holding, Instrument
from financial_dashboard.db.session import session
from financial_dashboard.portfolio.holdings import Lot, Quote, add_weights, position, totals
from financial_dashboard.read.events import display_symbol
from financial_dashboard.read.stock import cap_bucket


def _quote(s, nse_symbol: str | None) -> Quote | None:
    if not nse_symbol:
        return None
    bars = s.execute(
        select(DailyBar.date, DailyBar.close)
        .where(DailyBar.symbol == nse_symbol, DailyBar.close.is_not(None))
        .order_by(DailyBar.date.desc())
        .limit(2)
    ).all()
    if not bars:
        return None
    return Quote(
        close=bars[0].close,
        prev_close=bars[1].close if len(bars) > 1 else None,
        as_of=bars[0].date,
    )


def portfolio(owner: str | None = None) -> dict:
    with session() as s:
        rows = s.execute(
            select(Holding, Instrument)
            .join(Instrument, Instrument.isin == Holding.isin)
            .order_by(Holding.buy_date, Holding.id)
        ).all()
        owners = sorted({h.owner for h, _ in rows if h.owner})
        if owner:
            rows = [(h, i) for h, i in rows if h.owner == owner]

        by_isin: dict[str, tuple[Instrument, list[Lot]]] = {}
        for h, i in rows:
            lot = Lot(h.id, h.isin, h.qty, h.buy_price, h.owner, h.buy_date, h.note)
            by_isin.setdefault(h.isin, (i, []))[1].append(lot)

        positions = []
        for i, lots in by_isin.values():
            p = position(lots, _quote(s, i.nse_symbol))
            p.update(
                isin=i.isin,
                symbol=display_symbol(i),
                name=i.name,
                group=i.bse_group,
                is_sme=i.is_sme,
                is_illiquid=i.is_illiquid,
                cap_bucket=cap_bucket(i.mcap_cr),
                industry=i.industry,
                lots=[
                    {
                        "id": lot.id,
                        "owner": lot.owner,
                        "qty": lot.qty,
                        "buy_price": lot.buy_price,
                        "buy_date": lot.buy_date.isoformat() if lot.buy_date else None,
                        "note": lot.note,
                    }
                    for lot in lots
                ],
            )
            positions.append(p)

    add_weights(positions)
    positions.sort(key=lambda p: (p["value"] is None, -(p["value"] or p["invested"])))
    return {"owner": owner, "owners": owners, "totals": totals(positions), "positions": positions}
