"""Everything the stock page shows for one company."""

from datetime import timedelta
from statistics import mean

import numpy as np
from sqlalchemy import func, or_, select

from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import (
    Announcement,
    BoardMeeting,
    BseDailyBar,
    BulkBlockDeal,
    CorporateAction,
    DailyBar,
    ExpectedMoveRecord,
    Fundamental,
    Instrument,
    NewsItem,
    Shareholding,
)
from financial_dashboard.db.session import session
from financial_dashboard.portfolio import garch
from financial_dashboard.read import lineage
from financial_dashboard.read.events import _base_query, display_symbol, event_dict, pdf_url
from financial_dashboard.score.moved import MoveCalculator, to_ist

# approximate AMFI-style size buckets, ₹ crore
CAP_BUCKETS = ((100_000, "Large cap"), (33_000, "Mid cap"), (5_000, "Small cap"), (0, "Micro cap"))


def cap_bucket(mcap_cr: float | None) -> str | None:
    if not mcap_cr:
        return None
    return next(name for floor, name in CAP_BUCKETS if mcap_cr >= floor)


def plain_line(i: Instrument) -> str:
    parts = [
        p for p in (cap_bucket(i.mcap_cr), f"₹{i.mcap_cr:,.0f} cr" if i.mcap_cr else None) if p
    ]
    if i.is_sme:
        parts.append("SME platform: trades in fixed lots, thin volume")
    elif i.bse_status == "Suspended":
        parts.append("trading suspended on BSE")
    elif i.is_illiquid:
        parts.append(f"BSE group {i.bse_group}: restricted or thin trading")
    elif i.bse_group:
        parts.append(f"BSE group {i.bse_group}")
    if not i.nse_symbol:
        parts.append("listed on BSE only, so prices here are BSE's")
    return ", ".join(parts)


def price_stats(bars: list[dict]) -> dict | None:
    """`bars` ascending by date, each with close / vwap / deliv_pct / high / low. Pure."""
    if not bars:
        return None
    last = bars[-1]

    def change(n: int) -> float | None:
        if len(bars) <= n or not bars[-1 - n]["close"] or not last["close"]:
            return None
        return round((last["close"] / bars[-1 - n]["close"] - 1) * 100, 2)

    prior_deliv = [b["deliv_pct"] for b in bars[-21:-1] if b.get("deliv_pct") is not None]
    highs = [b["high"] for b in bars if b.get("high")]
    lows = [b["low"] for b in bars if b.get("low")]
    return {
        "date": last["date"],
        "close": last["close"],
        "chg_1d_pct": change(1),
        "chg_1w_pct": change(5),
        "chg_1m_pct": change(21),
        "range_high": max(highs) if highs else None,
        "range_low": min(lows) if lows else None,
        "range_sessions": len(bars),
        "deliv_pct": last.get("deliv_pct"),
        "deliv_pct_avg20": round(mean(prior_deliv), 2) if prior_deliv else None,
        "close_vs_vwap_pct": round((last["close"] / last["vwap"] - 1) * 100, 2)
        if last.get("vwap") and last["close"]
        else None,
    }


def find_instrument(s, symbol: str) -> Instrument | None:
    key = symbol.strip().upper()
    return s.scalar(
        select(Instrument)
        .where(
            or_(
                func.upper(Instrument.nse_symbol) == key,
                func.upper(Instrument.bse_symbol) == key,
                Instrument.bse_scrip_cd == key,
                Instrument.isin == key,
            )
        )
        .order_by(Instrument.nse_symbol.is_(None))  # prefer the row that has an NSE symbol
        .limit(1)
    )


def _figures(s, i: Instrument) -> dict | None:
    """The company's latest valuation and profitability, with its industry's middle P/E beside
    it — the one number that says whether this P/E is high or low for this kind of company."""
    f = s.scalars(
        select(Fundamental)
        .where(Fundamental.isin == i.isin)
        .order_by(Fundamental.as_of.desc())
        .limit(1)
    ).first()
    if f is None:
        return None
    peers: list[float] = []
    if i.industry:
        newest = (
            select(Fundamental.isin, func.max(Fundamental.as_of).label("as_of"))
            .group_by(Fundamental.isin)
            .subquery()
        )
        peers = [
            pe
            for (pe,) in s.execute(
                select(Fundamental.pe)
                .join(
                    newest,
                    (Fundamental.isin == newest.c.isin) & (Fundamental.as_of == newest.c.as_of),
                )
                .join(Instrument, Instrument.isin == Fundamental.isin)
                .where(Instrument.industry == i.industry, Fundamental.pe > 0)
            ).all()
        ]
    peers.sort()
    mid = len(peers) // 2
    median = (
        (peers[mid] if len(peers) % 2 else (peers[mid - 1] + peers[mid]) / 2) if peers else None
    )
    return {
        "as_of": f.as_of.isoformat(),
        "basis": f.basis,
        # NSE results give EPS, P/E and margin; only BSE's had market value and P/B
        "source": "NSE" if f.mcap_cr is None and f.pb is None else "BSE",
        "eps": f.eps,
        "pe": f.pe,
        "pb": f.pb,
        "roe": f.roe,
        "opm": f.opm,
        "npm": f.npm,
        "mcap_cr": f.mcap_cr,
        "industry_pe": median,
        "industry_n": len(peers),
    }


# the chart gets the whole history (2020 on, about 1,700 sessions) so 3Y and 5Y views exist and a
# 200-day average is real at the left edge; the figures above it stay on the last year
CHART_SESSIONS = 1800
STATS_SESSIONS = 260


def _bars(s, i: Instrument) -> list[dict]:
    """Daily closes for the chart, from NSE where the company lists there and from BSE where
    it does not. BSE's file has no delivery share or average price, so those stay empty."""
    if i.nse_symbol:
        rows = s.scalars(
            select(DailyBar)
            .where(lineage.bar_filter(s, i.nse_symbol))  # through old tickers after a rename
            .order_by(DailyBar.date.desc())
            .limit(CHART_SESSIONS)
        ).all()
    else:
        rows = s.scalars(
            select(BseDailyBar)
            .where(BseDailyBar.isin == i.isin)
            .order_by(BseDailyBar.date.desc())
            .limit(CHART_SESSIONS)
        ).all()
    return [
        {
            "date": b.date.isoformat(),
            "open": b.open,
            "high": b.high,
            "low": b.low,
            "close": b.close,
            "vwap": getattr(b, "vwap", None),
            "volume": b.volume,
            "deliv_pct": getattr(b, "deliv_pct", None),
        }
        for b in reversed(rows)
    ]


def _ownership(s, i: Instrument) -> list[dict]:
    """Who owned the company at each of the last filed quarters, oldest first."""
    rows = s.scalars(
        select(Shareholding)
        .where(Shareholding.isin == i.isin)
        .order_by(Shareholding.as_of.desc())
        .limit(8)
    ).all()
    return [
        {
            "as_of": r.as_of.isoformat(),
            "promoter_pct": r.promoter_pct,
            "public_pct": r.public_pct,
        }
        for r in reversed(rows)
    ]


def stock_page(symbol: str, filings_limit: int = 60) -> dict | None:
    today = today_ist()
    with session() as s:
        i = find_instrument(s, symbol)
        if i is None:
            return None
        bars = _bars(s, i)
        # imported here: read.portfolio imports this module for cap_bucket
        from financial_dashboard.read.portfolio import series_for

        volatility = garch.as_dict(garch.from_prices(np.array(series_for(s, i).values)))
        from financial_dashboard.read.ahead import results_history

        results_days = results_history(s, i) if i.nse_symbol else None
        em = s.scalar(
            select(ExpectedMoveRecord)
            .where(
                ExpectedMoveRecord.isin == i.isin,
                ExpectedMoveRecord.as_of >= today - timedelta(days=3),
            )
            .order_by(ExpectedMoveRecord.as_of.desc())
            .limit(1)
        )
        expected = (
            {
                "as_of": em.as_of.isoformat(),
                "expiry": em.expiry.isoformat(),
                "results_date": em.results_date.isoformat() if em.results_date else None,
                "days": em.days,
                "spot": em.spot,
                "strike": em.strike,
                "straddle": em.straddle,
                "iv_pct": em.iv_pct,
                "move_pct": em.move_pct,
                "move_rs": em.move_rs,
                "event_move_pct": em.event_move_pct if em.results_date else None,
            }
            if em
            else None
        )
        calc = MoveCalculator(s)
        q = (
            _base_query()
            .where(Announcement.isin == i.isin, Announcement.event_type.is_not(None))
            .order_by(Announcement.filed_at.desc())
            .limit(filings_limit)
        )
        filings = [event_dict(s, calc, a, e, sc, inst) for a, e, sc, inst in s.execute(q)]
        other = s.execute(
            select(
                Announcement.filed_at,
                Announcement.category_norm,
                Announcement.subcategory_norm,
                Announcement.headline,
                Announcement.attachment,
            )
            .where(Announcement.isin == i.isin, Announcement.event_type.is_(None))
            .order_by(Announcement.filed_at.desc())
            .limit(30)
        ).all()
        match = [BoardMeeting.isin == i.isin]
        if i.nse_symbol:
            match.append(BoardMeeting.symbol == i.nse_symbol)
        meetings = s.scalars(
            select(BoardMeeting)
            .where(or_(*match), BoardMeeting.meeting_date >= today)
            .order_by(BoardMeeting.meeting_date)
            .limit(10)
        ).all()
        ca_match = [CorporateAction.isin == i.isin]
        if i.nse_symbol:
            ca_match.append(CorporateAction.symbol == i.nse_symbol)
        actions = s.scalars(
            select(CorporateAction)
            .where(or_(*ca_match), CorporateAction.ex_date >= today - timedelta(days=30))
            .order_by(CorporateAction.ex_date)
            .limit(15)
        ).all()
        deals = (
            s.scalars(
                select(BulkBlockDeal)
                .where(BulkBlockDeal.symbol == i.nse_symbol)
                .order_by(BulkBlockDeal.date.desc())
                .limit(20)
            ).all()
            if i.nse_symbol
            else []
        )
        news = s.scalars(
            select(NewsItem)
            .where(NewsItem.matched_isin == i.isin)
            .order_by(NewsItem.published_at.desc())
            .limit(15)
        ).all()
        return {
            "instrument": {
                "isin": i.isin,
                "symbol": display_symbol(i),
                "nse_symbol": i.nse_symbol,
                "bse_symbol": i.bse_symbol,
                "bse_scrip_cd": i.bse_scrip_cd,
                "name": i.name,
                "industry": i.industry,
                "group": i.bse_group,
                "status": i.bse_status,
                "is_sme": i.is_sme,
                "is_illiquid": i.is_illiquid,
                "mcap_cr": i.mcap_cr,
                "mcap_as_of": i.mcap_as_of.isoformat() if i.mcap_as_of else None,
                "cap_bucket": cap_bucket(i.mcap_cr),
                "plain_line": plain_line(i),
            },
            "figures": _figures(s, i),
            "ownership": _ownership(s, i),
            "price": price_stats(bars[-STATS_SESSIONS:]),
            "volatility": volatility,
            "expected_move": expected,
            "results_days": results_days,
            "bars": bars,
            "filings": filings,
            "other_filings": [
                {
                    "filed_at": to_ist(r.filed_at).isoformat(),
                    "category": r.category_norm,
                    "subcategory": r.subcategory_norm,
                    "headline": " ".join((r.headline or "").split())[:240],
                    "pdf_url": pdf_url(r.attachment),
                }
                for r in other
            ],
            "board_meetings": [
                {
                    "meeting_date": m.meeting_date.isoformat(),
                    "purpose": m.purpose,
                    "description": m.description,
                    "days_away": (m.meeting_date - today).days,
                }
                for m in meetings
            ],
            "corporate_actions": [
                {
                    "ex_date": c.ex_date.isoformat(),
                    "record_date": c.record_date.isoformat() if c.record_date else None,
                    "subject": c.subject,
                    "upcoming": c.ex_date >= today,
                }
                for c in actions
            ],
            "deals": [
                {
                    "date": d.date.isoformat(),
                    "deal_type": d.deal_type,
                    "client_name": d.client_name,
                    "buy_sell": d.buy_sell,
                    "qty": d.qty,
                    "price": d.price,
                    "value_cr": round(d.qty * d.price / 1e7, 2),
                }
                for d in deals
            ],
            "news": [
                {
                    "title": n.title,
                    "url": n.url,
                    "source": n.source,
                    "published_at": n.published_at.isoformat(),
                }
                for n in news
            ],
        }
