"""The portfolio page: every holding priced at the last close, one line per company."""

from datetime import timedelta

from sqlalchemy import select

from financial_dashboard.db.models import DailyBar, Holding, Instrument
from financial_dashboard.db.session import session
from financial_dashboard.portfolio.holdings import Lot, Quote, add_weights, position, totals
from financial_dashboard.portfolio.performance import (
    Bar,
    Series,
    against_benchmark,
    basket_return,
    value_history,
)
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


# A Nifty 50 index fund that trades like a share, so its price is already in daily_bar. It is
# also the fair comparison: money the family could really have put there instead.
BENCHMARK_SYMBOL = "NIFTYBEES"
BENCHMARK_NAME = "Nifty 50 index fund (NIFTYBEES)"
PERIODS = (("1w", 7), ("1m", 30), ("3m", 91), ("6m", 182), ("1y", 365))


def _series(s, symbol: str) -> Series:
    rows = s.execute(
        select(DailyBar.date, DailyBar.close, DailyBar.prev_close)
        .where(DailyBar.symbol == symbol, DailyBar.close.is_not(None))
        .order_by(DailyBar.date)
    ).all()
    return Series([Bar(r.date, r.close, r.prev_close) for r in rows])


def performance(owner: str | None = None) -> dict:
    """Value over time, period returns of today's holdings, and the same money in the index."""
    with session() as s:
        rows = s.execute(
            select(Holding, Instrument).join(Instrument, Instrument.isin == Holding.isin)
        ).all()
        if owner:
            rows = [(h, i) for h, i in rows if h.owner == owner]
        lots = [Lot(h.id, h.isin, h.qty, h.buy_price, h.owner, h.buy_date, h.note) for h, _ in rows]
        symbols = {i.isin: i.nse_symbol for _, i in rows if i.nse_symbol}
        series = {isin: _series(s, sym) for isin, sym in symbols.items()}
        bench = _series(s, BENCHMARK_SYMBOL)

    series = {k: v for k, v in series.items() if v}
    days = bench.days  # the index fund trades every session, so its days are the calendar
    if not lots or not days:
        return {"owner": owner, "history": [], "periods": [], "benchmark": None, "sessions": 0}
    end = days[-1]
    history = value_history(days, lots, series)
    periods = []
    for key, back in PERIODS:
        start = end - timedelta(days=back)
        if start < days[0]:
            continue  # not enough history on record for this period yet
        r = basket_return(lots, series, start, end)
        b0, b1 = bench.at(start), bench.at(end)
        periods.append(
            {
                "key": key,
                "pct": r["pct"],
                "benchmark_pct": round((b1 / b0 - 1) * 100, 2) if b0 and b1 else None,
                "lots_covered": r["lots_covered"],
                "lots_total": r["lots_total"],
            }
        )
    return {
        "owner": owner,
        "from": days[0].isoformat(),
        "to": end.isoformat(),
        "sessions": len(days),
        "history": history,
        "periods": periods,
        "benchmark": {"name": BENCHMARK_NAME, **against_benchmark(lots, series, bench, end)},
    }
