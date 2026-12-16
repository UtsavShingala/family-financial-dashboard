"""The portfolio page: every holding priced at the last close, one line per company."""

import copy
import logging
import time
from dataclasses import asdict, dataclass
from datetime import date, timedelta

from sqlalchemy import func, or_, select

from financial_dashboard.core.time import IST, today_ist
from financial_dashboard.db.models import (
    Announcement,
    AnnouncementExtract,
    AnnouncementScore,
    BoardMeeting,
    BseDailyBar,
    BulkBlockDeal,
    CorporateAction,
    DailyBar,
    Fundamental,
    Holding,
    Instrument,
    Sale,
    Shareholding,
)
from financial_dashboard.db.session import session
from financial_dashboard.normalise.sectors import sector_of
from financial_dashboard.portfolio import ledger, splits
from financial_dashboard.portfolio.action import decide
from financial_dashboard.portfolio.health import HoldingFacts, check
from financial_dashboard.portfolio.holdings import Lot, Quote, add_weights, position, totals
from financial_dashboard.portfolio.performance import (
    Bar,
    Series,
    against_benchmark,
    basket_return,
    value_history,
)
from financial_dashboard.read import lineage
from financial_dashboard.read.calendar import is_results_meeting
from financial_dashboard.read.events import display_symbol
from financial_dashboard.read.stock import cap_bucket

log = logging.getLogger(__name__)


def _quote(s, i: Instrument) -> Quote | None:
    """The last two closes: NSE where the company lists there, BSE where it does not."""
    if i.nse_symbol:
        bars = s.execute(
            select(DailyBar.date, DailyBar.close)
            .where(DailyBar.symbol == i.nse_symbol, DailyBar.close.is_not(None))
            .order_by(DailyBar.date.desc())
            .limit(2)
        ).all()
    else:
        bars = s.execute(
            select(BseDailyBar.date, BseDailyBar.close)
            .where(BseDailyBar.isin == i.isin, BseDailyBar.close.is_not(None))
            .order_by(BseDailyBar.date.desc())
            .limit(2)
        ).all()
    if not bars:
        return None
    return Quote(
        close=bars[0].close,
        prev_close=bars[1].close if len(bars) > 1 else None,
        as_of=bars[0].date,
    )


def _fundamentals(s) -> dict[str, Fundamental]:
    """The latest figures per company, whenever they were last collected."""
    newest = (
        select(Fundamental.isin, func.max(Fundamental.as_of).label("as_of"))
        .group_by(Fundamental.isin)
        .subquery()
    )
    rows = s.scalars(
        select(Fundamental).join(
            newest,
            (Fundamental.isin == newest.c.isin) & (Fundamental.as_of == newest.c.as_of),
        )
    ).all()
    return {f.isin: f for f in rows}


def _last_roe(s) -> dict[str, tuple[float, date]]:
    """The most recent ROE on record per company, with its date. NSE's quarterly results carry no
    equity, so newer rows have none; ROE moves slowly (a year's profit over equity), and the last
    known figure, shown with its date, says more than silence."""
    rows = s.execute(
        select(Fundamental.isin, Fundamental.roe, Fundamental.as_of)
        .where(Fundamental.roe.is_not(None))
        .order_by(Fundamental.isin, Fundamental.as_of.desc())
    ).all()
    out: dict[str, tuple[float, date]] = {}
    for isin, roe, as_of in rows:
        out.setdefault(isin, (roe, as_of))
    return out


def _industry_pe(s, figures: dict[str, Fundamental]) -> dict[str, tuple[float, int]]:
    """Industry -> (middle P/E, how many companies). The middle company, not the average, so one
    richly priced name cannot make a whole industry look expensive."""
    industries = dict(
        s.execute(
            select(Instrument.isin, Instrument.industry).where(Instrument.industry.is_not(None))
        ).all()
    )
    by: dict[str, list[float]] = {}
    for isin, f in figures.items():
        name = industries.get(isin)
        if name and f.pe and f.pe > 0:
            by.setdefault(name, []).append(f.pe)
    out = {}
    for name, pes in by.items():
        pes.sort()
        mid = len(pes) // 2
        out[name] = (pes[mid] if len(pes) % 2 else (pes[mid - 1] + pes[mid]) / 2, len(pes))
    return out


def _ownership(s) -> dict[str, list[Shareholding]]:
    """The last two filed quarters per company: the change is what the rule reads."""
    rows = s.scalars(
        select(Shareholding).order_by(Shareholding.isin, Shareholding.as_of.desc())
    ).all()
    out: dict[str, list[Shareholding]] = {}
    for r in rows:
        kept = out.setdefault(r.isin, [])
        if len(kept) < 2:
            kept.append(r)
    return out


@dataclass
class Book:
    """Purchases and sales of the family (or one owner), with sales already matched FIFO."""

    owners: list[str]
    instruments: dict[str, Instrument]
    lots: list[Lot]  # every purchase as entered
    sales: list[ledger.Sale]
    open_lots: list[Lot]  # what is still held after the sales
    matched: list[ledger.Matched]


def _lot(h: Holding) -> Lot:
    return Lot(
        h.id,
        h.isin,
        h.qty,
        h.buy_price,
        h.owner,
        h.buy_date,
        h.note,
        h.split_adjusted_to,
        h.created_at.astimezone(IST).date(),
    )


def book(s, owner: str | None = None) -> Book:
    rows = s.execute(
        select(Holding, Instrument)
        .join(Instrument, Instrument.isin == Holding.isin)
        .order_by(Holding.buy_date, Holding.id)
    ).all()
    owners = sorted({h.owner for h, _ in rows if h.owner})
    if owner:
        rows = [(h, i) for h, i in rows if h.owner == owner]
    lots = [_lot(h) for h, _ in rows]
    sales = [
        ledger.Sale(x.id, x.isin, x.qty, x.price, x.sold_on, x.owner, x.note)
        for x in s.scalars(select(Sale).order_by(Sale.sold_on, Sale.id))
        if not owner or x.owner == owner
    ]
    try:
        open_lots, matched = ledger.apply_sales(lots, sales)
    except ledger.LedgerError:
        log.warning("a sale is bigger than the purchases it matches; counted as far as they go")
        open_lots, matched = ledger.apply_sales(lots, sales, strict=False)
    return Book(owners, {i.isin: i for _, i in rows}, lots, sales, open_lots, matched)


def _lot_dict(lot: Lot, split: dict | None = None) -> dict:
    return {
        "id": lot.id,
        "owner": lot.owner,
        "qty": lot.qty,
        "buy_price": lot.buy_price,
        "buy_date": lot.buy_date.isoformat() if lot.buy_date else None,
        "note": lot.note,
        "split": split,
    }


def share_events_for(s, i: Instrument, bars_from: date | None = None) -> list[splits.Resolved]:
    """Splits and bonuses of one company: read from its prices, settled by the exchange's record.
    `bars_from` reads only the prices from that day on, when older events do not matter."""
    start = bars_from or date.min
    if i.nse_symbol:
        rows = s.execute(
            select(DailyBar.date, DailyBar.close, DailyBar.prev_close)
            .where(lineage.bar_filter(s, i.nse_symbol), DailyBar.date >= start)
            .order_by(DailyBar.date)
        ).all()
    else:
        rows = s.execute(
            select(BseDailyBar.date, BseDailyBar.close, BseDailyBar.prev_close)
            .where(BseDailyBar.isin == i.isin, BseDailyBar.date >= start)
            .order_by(BseDailyBar.date)
        ).all()
    match = [CorporateAction.isin == i.isin]
    if i.nse_symbol:
        match.append(CorporateAction.symbol == i.nse_symbol)
    actions: dict[date, list[str]] = {}
    for ex, subject in s.execute(
        select(CorporateAction.ex_date, CorporateAction.subject).where(or_(*match)).distinct()
    ).all():
        actions.setdefault(ex, []).append(subject)
    events = splits.share_events([Bar(d, c, pc) for d, c, pc in rows])
    return splits.resolve(events, actions)


def split_since_purchase(lot: Lot, events: list[splits.Resolved]) -> dict | None:
    """Share changes after a purchase that its quantity does not include yet, or None.

    Counted from the later of the buy date and the last adjustment. With neither, from the day it
    was typed in: whether an older split is in the quantity cannot be told, but one that came
    afterwards certainly is not (AvenuesAI's 10-into-1 consolidation of October 2026)."""
    starts = [d for d in (lot.buy_date, lot.split_adjusted_to) if d]
    after = max(starts) if starts else lot.entered_on
    if after is None:
        return None
    later = [e for e in events if e.day > after]
    if not later:
        return None
    factor = 1.0
    for e in later:
        factor *= e.factor
    return {
        "factor": round(factor, 6),
        "confirmed": all(e.confirmed for e in later),
        "through": later[-1].day.isoformat(),
        "new_qty": round(lot.qty * factor, 4),
        "new_price": round(lot.buy_price / factor, 4),
        "events": [
            {
                "date": e.day.isoformat(),
                "factor": e.factor,
                "confirmed": e.confirmed,
                "what": e.subject or splits.describe(e.factor),
            }
            for e in later
        ],
    }


def _dividend_actions(s, isins: set[str]) -> list[tuple[str, date, str]]:
    """(isin, ex-date, subject) of corporate actions for these companies, matched by ISIN or by
    NSE symbol (some rows arrive without an ISIN)."""
    if not isins:
        return []
    sym = dict(
        s.execute(
            select(Instrument.nse_symbol, Instrument.isin).where(
                Instrument.isin.in_(isins), Instrument.nse_symbol.is_not(None)
            )
        ).all()
    )
    rows = s.execute(
        select(
            CorporateAction.isin,
            CorporateAction.symbol,
            CorporateAction.ex_date,
            CorporateAction.subject,
        )
        .where(or_(CorporateAction.isin.in_(isins), CorporateAction.symbol.in_(list(sym))))
        .where(CorporateAction.subject.ilike("%dividend%"))
    ).all()
    seen, out = set(), []
    for isin, symbol, ex, subject in rows:
        key = (isin if isin in isins else sym.get(symbol), ex, subject)
        if key[0] and key not in seen:
            seen.add(key)
            out.append(key)
    return out


def _share_changes(s, instruments: dict[str, Instrument]) -> dict[str, list[tuple[date, float]]]:
    """Splits and bonuses on the exchange's record, for counting the shares an old dividend was
    paid on. The record starts with the dividends, so none is missed for them."""
    sym = {i.nse_symbol: isin for isin, i in instruments.items() if i.nse_symbol}
    rows = s.execute(
        select(
            CorporateAction.isin,
            CorporateAction.symbol,
            CorporateAction.ex_date,
            CorporateAction.subject,
        ).where(or_(CorporateAction.isin.in_(instruments), CorporateAction.symbol.in_(list(sym))))
    ).all()
    out: dict[str, dict[tuple[date, str], float]] = {}
    for isin, symbol, ex, subject in rows:
        factor = splits.share_change(subject)
        key = isin if isin in instruments else sym.get(symbol)
        if key and factor and factor != 1.0:
            out.setdefault(key, {})[ex, subject] = factor
    return {k: [(ex, f) for (ex, _), f in sorted(v.items())] for k, v in out.items()}


def split_plan(holding_id: int) -> dict | None:
    """What adjusting one purchase for splits since it was bought would do, or None."""
    with session() as s:
        h = s.get(Holding, holding_id)
        if h is None:
            return None
        i = s.get(Instrument, h.isin)
        return split_since_purchase(_lot(h), share_events_for(s, i))


# The whole view takes most of a second and several pages (and the co-pilot) ask for it. It changes
# when a purchase or sale is edited, or when new prices land: the first is part of the key, so an
# edit shows at once; the second shows within the time limit.
PORTFOLIO_TTL_S = 300
_portfolio_cache: dict[str | None, tuple[float, int, dict]] = {}


def _entries(s) -> int:
    """A fingerprint of every purchase and sale as entered."""
    rows = [tuple(r) for r in s.execute(select(*Holding.__table__.c).order_by(Holding.id))]
    rows += [tuple(r) for r in s.execute(select(*Sale.__table__.c).order_by(Sale.id))]
    return hash(tuple(rows))


def portfolio(owner: str | None = None) -> dict:
    with session() as s:
        entries = _entries(s)
    hit = _portfolio_cache.get(owner)
    if hit and hit[1] == entries and time.monotonic() - hit[0] < PORTFOLIO_TTL_S:
        return copy.deepcopy(hit[2])  # pages add to what they are given
    out = _portfolio(owner)
    _portfolio_cache[owner] = (time.monotonic(), entries, copy.deepcopy(out))
    return out


def _portfolio(owner: str | None) -> dict:
    with session() as s:
        b = book(s, owner)
        owners = b.owners
        today = today_ist()
        payouts = ledger.dividends(
            b.lots,
            b.sales,
            _dividend_actions(s, set(b.instruments)),
            today,
            _share_changes(s, b.instruments),
        )
        realised: dict[str, float] = {}
        lot_isin = {lot.id: lot.isin for lot in b.lots}
        for m in b.matched:
            realised[lot_isin[m.lot_id]] = realised.get(lot_isin[m.lot_id], 0.0) + m.profit
        divs: dict[str, float] = {}
        for x in payouts:
            divs[x.isin] = divs.get(x.isin, 0.0) + x.amount

        by_isin: dict[str, tuple[Instrument, list[Lot]]] = {}
        for lot in b.open_lots:
            by_isin.setdefault(lot.isin, (b.instruments[lot.isin], []))[1].append(lot)

        # splits after a purchase, read from the first price that could show one
        counted_from: dict[str, date] = {}
        for lot in b.lots:
            d = max(filter(None, (lot.buy_date, lot.split_adjusted_to)), default=lot.entered_on)
            if d:
                counted_from[lot.isin] = min(d, counted_from.get(lot.isin, d))
        events_by_isin = {
            isin: share_events_for(s, b.instruments[isin], d - timedelta(days=14))
            for isin, d in counted_from.items()
        }

        def extras(isin: str) -> dict:
            events = events_by_isin.get(isin, [])
            return {
                # the purchases as entered, for editing; quantities above are what is still held
                "lots": [
                    _lot_dict(lot, split_since_purchase(lot, events))
                    for lot in b.lots
                    if lot.isin == isin
                ],
                "sales": [
                    {
                        "id": x.id,
                        "owner": x.owner,
                        "qty": x.qty,
                        "price": x.price,
                        "sold_on": x.sold_on.isoformat(),
                        "note": x.note,
                    }
                    for x in b.sales
                    if x.isin == isin
                ],
                "realised_pnl": round(realised[isin], 2) if isin in realised else None,
                "dividends": round(divs[isin], 2) if isin in divs else None,
            }

        positions = []
        for i, lots in by_isin.values():
            p = position(lots, _quote(s, i))
            p.update(
                isin=i.isin,
                symbol=display_symbol(i),
                name=i.name,
                group=i.bse_group,
                is_sme=i.is_sme,
                is_illiquid=i.is_illiquid,
                cap_bucket=cap_bucket(i.mcap_cr),
                industry=sector_of(i.isin, i.name, i.industry),
                **extras(i.isin),
            )
            positions.append(p)
        # companies sold completely: no position any more, but their profit is real
        closed = [
            {"isin": isin, "symbol": display_symbol(i), "name": i.name, **extras(isin)}
            for isin, i in b.instruments.items()
            if isin not in by_isin
        ]

        add_weights(positions)
        bench = benchmark_series(s)
        figures = _fundamentals(s)
        last_roe = _last_roe(s)
        industry_pe = _industry_pe(s, figures)
        owners_by_isin = _ownership(s)
        priced = sum(1 for p in positions if p["value"] is not None)
        for p, (i, _) in zip(positions, by_isin.values(), strict=True):
            f = figures.get(i.isin)
            p["figures"] = (
                {
                    "as_of": f.as_of.isoformat(),
                    "basis": f.basis,
                    # NSE results give EPS, P/E and margin; only BSE's had market value and P/B
                    "source": "NSE" if f.mcap_cr is None and f.pb is None else "BSE",
                    "eps": f.eps,
                    "pe": f.pe,
                    "pb": f.pb,
                    "roe": f.roe if f.roe is not None else last_roe.get(i.isin, (None, None))[0],
                    # set only when the ROE is older than the other figures
                    "roe_as_of": None
                    if f.roe is not None or i.isin not in last_roe
                    else last_roe[i.isin][1].isoformat(),
                    "opm": f.opm,
                    "npm": f.npm,
                    "mcap_cr": f.mcap_cr,
                    "industry_pe": industry_pe.get(i.industry or "", (None, 0))[0],
                    "industry_n": industry_pe.get(i.industry or "", (None, 0))[1],
                }
                if f
                else None
            )
            held_by = owners_by_isin.get(i.isin, [])
            p["ownership"] = (
                {
                    "as_of": held_by[0].as_of.isoformat(),
                    "promoter_pct": held_by[0].promoter_pct,
                    "public_pct": held_by[0].public_pct,
                    "promoter_prev_pct": held_by[1].promoter_pct if len(held_by) > 1 else None,
                    "prev_as_of": held_by[1].as_of.isoformat() if len(held_by) > 1 else None,
                }
                if held_by
                else None
            )
            observations = check(_facts(s, i, p, bench, today, f, industry_pe, held_by, last_roe))
            p["health"] = [asdict(o) for o in observations]
            p["action"] = asdict(decide(observations, p["weight_pct"], priced))

    positions.sort(key=lambda p: (p["value"] is None, -(p["value"] or p["invested"])))
    t = totals(positions)
    t.update(_returns(b, positions, payouts, today))
    return {
        "owner": owner,
        "owners": owners,
        "totals": t,
        "positions": positions,
        "closed": closed,
        "dividends": [
            {
                "isin": x.isin,
                "symbol": display_symbol(b.instruments[x.isin]),
                "ex_date": x.ex_date.isoformat(),
                "per_share": x.per_share,
                "qty": x.qty,
                "amount": round(x.amount, 2),
            }
            for x in reversed(payouts)
        ],
        "dividends_since": DIVIDENDS_SINCE,
    }


# corporate actions (and so dividends) are on record from this day (jobs/history.py filled them
# back to here); earlier ones are not counted
DIVIDENDS_SINCE = "2024-01-01"


def _returns(b: Book, positions: list[dict], payouts: list, today: date) -> dict:
    """Realised profit, dividends, and XIRR when every purchase has a date."""
    realised = sum(m.profit for m in b.matched)
    dividends = sum(x.amount for x in payouts)
    undated = sum(1 for lot in b.lots if lot.buy_date is None)
    unpriced = any(p["value"] is None for p in positions)
    rate, why = None, None
    if not b.lots:
        why = "no purchases"
    elif undated:
        why = f"{undated} of {len(b.lots)} purchases have no buy date"
    elif unpriced:
        why = "a holding has no price"
    else:
        flows = [(lot.buy_date, -lot.qty * lot.buy_price) for lot in b.lots]
        flows += [(x.sold_on, x.qty * x.price) for x in b.sales]
        flows += [(x.ex_date, x.amount) for x in payouts]
        flows.append((today, sum(p["value"] for p in positions)))
        rate = ledger.xirr(flows)
        why = None if rate is not None else "not enough time between the first purchase and today"
    return {
        "realised_pnl": round(realised, 2),
        "dividends": round(dividends, 2),
        # of those, the part that assumes purchases without a buy date were held all along
        "dividends_assumed": round(sum(x.assumed for x in payouts), 2),
        "undated_purchases": undated,
        "xirr_pct": round(rate * 100, 2) if rate is not None else None,
        "xirr_missing": why,
        "sales_count": len(b.sales),
    }


# A Nifty 50 index fund that trades like a share, so its price is already in daily_bar. It is
# also the fair comparison: money the family could really have put there instead.
BENCHMARK_SYMBOL = "NIFTYBEES"
BENCHMARK_NAME = "Nifty 50 index fund (NIFTYBEES)"
# a period is shown only once the price history reaches back that far
PERIODS = (
    ("1w", 7),
    ("1m", 30),
    ("3m", 91),
    ("6m", 182),
    ("1y", 365),
    ("3y", 1095),
    ("5y", 1826),
)


def _bse_series(s, isin: str) -> Series:
    """The same, from BSE, for a company NSE does not list."""
    rows = s.execute(
        select(BseDailyBar.date, BseDailyBar.close, BseDailyBar.prev_close)
        .where(BseDailyBar.isin == isin, BseDailyBar.close.is_not(None))
        .order_by(BseDailyBar.date)
    ).all()
    return Series([Bar(r.date, r.close, r.prev_close) for r in rows])


# Every page reads dozens of price histories, and building them on each request made Portfolio take
# 3 s and the weekly brief 14 s. They change when a new day's prices land, so each is kept until the
# newest price date moves (looked up at most once a minute), and never longer than a few hours,
# which picks up a backfill that adds older days.
SERIES_MAX_AGE_S = 4 * 3600
_STAMP_EVERY_S = 60
_series_cache: dict[str, tuple[float, tuple, Series]] = {}
_stamp: tuple[float, tuple] | None = None


def _newest_prices() -> tuple:
    global _stamp
    now = time.monotonic()
    if _stamp is None or now - _stamp[0] > _STAMP_EVERY_S:
        with session() as s:
            days = (
                s.scalar(select(func.max(DailyBar.date))),
                s.scalar(select(func.max(BseDailyBar.date))),
            )
        _stamp = (now, days)
    return _stamp[1]


def _cached_series(key: str, build) -> Series:
    stamp, now = _newest_prices(), time.monotonic()
    hit = _series_cache.get(key)
    if hit and hit[1] == stamp and now - hit[0] < SERIES_MAX_AGE_S:
        return hit[2]
    value = build()
    _series_cache[key] = (now, stamp, value)
    return value


def series_for(s, i: Instrument) -> Series:
    """One company's price history, from whichever exchange lists it, through its old tickers."""
    if i.nse_symbol:
        return _cached_series(f"nse:{i.nse_symbol}", lambda: _series(s, i.nse_symbol, renames=True))
    return _cached_series(f"bse:{i.isin}", lambda: _bse_series(s, i.isin))


def benchmark_series(s) -> Series:
    """The index fund's price history: the yardstick, and the calendar of sessions."""
    return _cached_series(f"bench:{BENCHMARK_SYMBOL}", lambda: _series(s, BENCHMARK_SYMBOL))


def _series(s, symbol: str, renames: bool = False) -> Series:
    which = lineage.bar_filter(s, symbol) if renames else DailyBar.symbol == symbol
    rows = s.execute(
        select(DailyBar.date, DailyBar.close, DailyBar.prev_close)
        .where(which, DailyBar.close.is_not(None))
        .order_by(DailyBar.date)
    ).all()
    return Series([Bar(r.date, r.close, r.prev_close) for r in rows])


def performance(owner: str | None = None) -> dict:
    """Value over time, period returns of today's holdings, and the same money in the index."""
    with session() as s:
        b = book(s, owner)
        lots = b.open_lots  # today's holdings: what is still held after sales
        series = {isin: series_for(s, i) for isin, i in b.instruments.items()}
        bench = benchmark_series(s)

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


FILING_LOOKBACK_DAYS = 14
DEAL_LOOKBACK_DAYS = 30
QUIET_TIERS = ("NOT_MATERIAL",)


def _facts(
    s,
    i: Instrument,
    p: dict,
    bench: Series,
    today: date,
    figures: Fundamental | None = None,
    industry_pe: dict[str, tuple[float, int]] | None = None,
    held_by: list[Shareholding] | None = None,
    last_roe: dict[str, tuple[float, date]] | None = None,
) -> HoldingFacts:
    """Gather what the health rules need for one company. Small, indexed queries only."""
    series = series_for(s, i)

    match = [BoardMeeting.isin == i.isin]
    if i.nse_symbol:
        match.append(BoardMeeting.symbol == i.nse_symbol)
    meetings = s.scalars(
        select(BoardMeeting)
        .where(or_(*match), BoardMeeting.meeting_date >= today)
        .order_by(BoardMeeting.meeting_date)
        .limit(5)
    ).all()
    results_in = next(
        (
            (m.meeting_date - today).days
            for m in meetings
            if is_results_meeting(m.purpose, m.description)
        ),
        None,
    )

    filings = s.execute(
        select(Announcement.filed_on, Announcement.event_type, AnnouncementExtract.value_cr)
        .join(AnnouncementScore, AnnouncementScore.announcement_id == Announcement.id)
        .outerjoin(AnnouncementExtract, AnnouncementExtract.announcement_id == Announcement.id)
        .where(
            Announcement.isin == i.isin,
            Announcement.event_type.is_not(None),
            Announcement.revision_of.is_(None),
            Announcement.filed_on >= today - timedelta(days=FILING_LOOKBACK_DAYS),
            AnnouncementScore.tier.not_in(QUIET_TIERS),
        )
        .order_by(Announcement.filed_at.desc())
        .limit(2)
    ).all()

    deals = (
        s.scalars(
            select(BulkBlockDeal)
            .where(
                BulkBlockDeal.symbol == i.nse_symbol,
                BulkBlockDeal.date >= today - timedelta(days=DEAL_LOOKBACK_DAYS),
            )
            .order_by(BulkBlockDeal.date.desc())
            .limit(2)
        ).all()
        if i.nse_symbol
        else []
    )

    return HoldingFacts(
        series=series,
        today=today,
        pnl_pct=p["pnl_pct"],
        weight_pct=p["weight_pct"],
        is_sme=bool(i.is_sme),
        is_illiquid=bool(i.is_illiquid),
        bench=bench,
        results_in_days=results_in,
        eps=figures.eps if figures else None,
        pe=figures.pe if figures else None,
        roe=(
            figures.roe
            if figures and figures.roe is not None
            else (last_roe or {}).get(i.isin, (None, None))[0]
        ),
        industry=i.industry,
        industry_pe=(industry_pe or {}).get(i.industry or "", (None, 0))[0],
        industry_n=(industry_pe or {}).get(i.industry or "", (None, 0))[1],
        promoter_pct=held_by[0].promoter_pct if held_by else None,
        promoter_prev_pct=held_by[1].promoter_pct if held_by and len(held_by) > 1 else None,
        promoter_quarter=held_by[0].as_of.strftime("%b %Y") if held_by else None,
        recent_filings=[
            {
                "label": f.event_type.replace("_", " ").lower()
                + (f" worth ₹{f.value_cr:,.0f} cr" if f.value_cr else ""),
                "days_ago": (today - f.filed_on).days,
            }
            for f in filings
        ],
        recent_deals=[
            {
                "client": d.client_name.title()[:60],
                "side": d.buy_sell[:1].upper(),
                "value_cr": d.qty * d.price / 1e7,
                "days_ago": (today - d.date).days,
            }
            for d in deals
        ],
    )
