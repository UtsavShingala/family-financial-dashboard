"""What is coming for the family's stocks, and what history says about it.

For each results meeting in the next weeks: how this stock moved on its past results days
(against the Nifty fund), the range that gives for this one at today's swing size, what the
options market prices when it was read, how the peers that already reported moved, and the
family's rupees at stake. Holdings whose results date is not announced yet get an estimate from
their own past timing. For each ex-date: the dividend, its yield, the last day to buy, and how far
the price fell on this stock's past ex-dates next to the dividend.

Results times come from the quarterly filings (holdings, back to 2020) and, since Jan 2026, the
results filings in the announcements for every company; the earlier of the two wins, since the
XBRL can reach NSE hours after the PDF the market traded on.
"""

import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median

import numpy as np
from sqlalchemy import or_, select

from financial_dashboard.collect.nse.holidays import is_trading_day
from financial_dashboard.core.time import IST, today_ist
from financial_dashboard.db.models import (
    Announcement,
    BoardMeeting,
    CorporateAction,
    EventOutcome,
    ExpectedMoveRecord,
    Instrument,
    QuarterResult,
)
from financial_dashboard.db.session import session
from financial_dashboard.normalise.dividends import dividend_per_share
from financial_dashboard.portfolio import garch
from financial_dashboard.read.calendar import is_results_meeting
from financial_dashboard.read.portfolio import benchmark_series, book, series_for
from financial_dashboard.research import event_study as es

CACHE_TTL_S = 600
XBRL_LAG = timedelta(hours=36)  # a results PDF this long before the XBRL is the same results
PEER_LOOKBACK_DAYS = 30
EX_DATE_TIME = (9, 0)  # an ex-date "announcement" at the open: the reaction is the ex-date itself

_cache: dict[tuple, tuple[float, dict]] = {}


def _cached(key: tuple, build) -> dict:
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_TTL_S:
        return hit[1]
    value = build()
    _cache[key] = (time.monotonic(), value)
    return value


def _results_filings(s, isins: set[str]) -> dict[str, list[datetime]]:
    """Results filings in the announcements (from Jan 2026): outcome filings naming results."""
    rows = s.execute(
        select(Announcement.isin, Announcement.filed_at).where(
            Announcement.isin.in_(isins or {"-"}),
            Announcement.event_type.in_(("BOARD_OUTCOME", "RESULT")),
            Announcement.headline.ilike("%financial result%"),
        )
    ).all()
    out: dict[str, list[datetime]] = defaultdict(list)
    for isin, t in rows:
        out[isin].append(t.astimezone(IST))
    return out


def results_times(s, isins: set[str]) -> dict[str, list[datetime]]:
    """When each company's results came out, one time per quarter, oldest first."""
    filings = _results_filings(s, isins)
    stored: dict[str, list[datetime]] = defaultdict(list)
    for isin, t in s.execute(
        select(QuarterResult.isin, QuarterResult.announced_at).where(
            QuarterResult.isin.in_(isins or {"-"}), QuarterResult.announced_at.is_not(None)
        )
    ).all():
        stored[isin].append(t.astimezone(IST))
    out = {}
    for isin in isins:
        times = []
        for t in stored.get(isin, []):
            earlier = [f for f in filings.get(isin, []) if t - XBRL_LAG <= f <= t]
            times.append(min([t, *earlier]))
        times += filings.get(isin, [])  # quarters the filings know and the XBRL list does not
        out[isin] = es.same_quarter(times)
    return out


class _Prices:
    """The session calendar and the Nifty fund on it; each stock aligned to it on demand."""

    def __init__(self, s) -> None:
        bench = benchmark_series(s)
        self.s = s
        self.days: list[date] = list(bench.days)
        self.market: list[float | None] = list(bench.values)

    def stock(self, i: Instrument) -> tuple[list[float | None], object]:
        series = series_for(self.s, i)
        by_day = dict(zip(series.days, series.values, strict=False))
        return [by_day.get(d) for d in self.days], series


def _reaction_dict(r: es.Reaction) -> dict:
    return {
        "announced": r.announced.isoformat(),
        "day": r.day.isoformat(),
        "stock_pct": r.stock_pct,
        "market_pct": r.market_pct,
        "excess_pct": r.excess_pct,
        "normal_pct": r.normal_pct,
        "z": r.z,
        "before_pct": r.before_pct,
        "after_pct": r.after_pct,
    }


def _summary_dict(sm: es.Summary | None, now_pct: float | None) -> dict | None:
    if sm is None:
        return None
    rng = es.likely_range(sm, now_pct)
    return {
        "n": sm.n,
        "up": sm.up,
        "typical_pct": sm.typical_pct,
        "low_pct": sm.low_pct,
        "high_pct": sm.high_pct,
        "times_normal": sm.times_normal,
        "before_pct": sm.before_pct,
        "after_pct": sm.after_pct,
        "normal_now_pct": now_pct,
        "range": {"low_pct": rng[0], "high_pct": rng[1], "scaled": sm.z_low is not None}
        if rng
        else None,
    }


def _history(p: _Prices, i: Instrument, times: list[datetime]) -> dict:
    stock, series = p.stock(i)
    rs = es.reactions(times, p.days, stock, p.market)
    fit = garch.from_prices(np.array(series.values)) if series else None
    now = fit.now_pct if fit else None
    return {
        "reactions": rs,
        "summary": _summary_dict(es.summarise(rs), now),
        "last_close": series.values[-1] if series else None,
    }


def results_history(s, i: Instrument) -> dict | None:
    """Every past results day of one company on record, newest first, with the summary."""
    times = results_times(s, {i.isin}).get(i.isin, [])
    if not times:
        return None
    h = _history(_Prices(s), i, times)
    if not h["reactions"]:
        return None
    return {
        "summary": h["summary"],
        "reactions": [_reaction_dict(r) for r in reversed(h["reactions"])],
    }


def _last_day_to_buy(ex: date) -> date:
    """With T+1 settlement the ex-date is the record date: the session before it is the last
    one that buys the dividend."""
    d = ex - timedelta(days=1)
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return d


def estimated_results(times: list[datetime], ends: list[date]) -> dict | None:
    """When the next results should come, from how long after the same quarter's end they came
    in past years (the March quarter takes longer: it is the audited year)."""
    if not ends:
        return None
    last_end = max(ends)
    nxt = next_quarter_end(last_end)
    by_end = dict(zip(sorted(ends), _match_times(sorted(ends), times), strict=False))
    lags = [
        (t.date() - e).days
        for e, t in by_end.items()
        if t is not None and e.month == nxt.month and 0 < (t.date() - e).days < 120
    ][-3:]
    if not lags:
        return None
    return {
        "quarter_end": nxt.isoformat(),
        "date": (nxt + timedelta(days=round(median(lags)))).isoformat(),
        "earliest": (nxt + timedelta(days=min(lags))).isoformat(),
        "latest": (nxt + timedelta(days=max(lags))).isoformat(),
        "years": len(lags),
    }


_NEXT_END = {3: (0, 6, 30), 6: (0, 9, 30), 9: (0, 12, 31), 12: (1, 3, 31)}


def next_quarter_end(d: date) -> date:
    """The quarter end after `d`, itself a quarter end (Indian companies all use calendar
    quarters: June, September, December, March)."""
    dy, m, day = _NEXT_END[d.month]
    return date(d.year + dy, m, day)


def _match_times(ends: list[date], times: list[datetime]) -> list[datetime | None]:
    """For each quarter end, the first results time within 120 days after it."""
    out = []
    for e in ends:
        after = [t for t in times if 0 < (t.date() - e).days < 120]
        out.append(min(after) if after else None)
    return out


def _peers(s, industry: str | None, isin: str, when: date) -> list[dict]:
    """Same-industry companies whose results came out in the 30 days before `when` (this
    season's, so none yet for results still weeks away), and how their price took it the next
    session against the market (the reactions measured for every filing)."""
    if not industry:
        return []
    rows = s.execute(
        select(Instrument, Announcement.filed_on, EventOutcome.ret_1d, EventOutcome.mkt_1d)
        .join(Announcement, Announcement.isin == Instrument.isin)
        .join(EventOutcome, EventOutcome.announcement_id == Announcement.id)
        .where(
            Instrument.industry == industry,
            Instrument.isin != isin,
            Instrument.is_sme.is_(False),
            Announcement.filed_on >= when - timedelta(days=PEER_LOOKBACK_DAYS),
            Announcement.event_type.in_(("BOARD_OUTCOME", "RESULT")),
            Announcement.headline.ilike("%financial result%"),
            EventOutcome.ret_1d.is_not(None),
        )
        .order_by(Instrument.mcap_cr.desc().nulls_last(), Announcement.filed_on)
    ).all()
    seen, out = set(), []
    for i, filed, r1, m1 in rows:
        if i.isin in seen:
            continue
        seen.add(i.isin)
        out.append(
            {
                "symbol": i.nse_symbol,
                "name": i.name,
                "filed_on": filed.isoformat(),
                "excess_pct": round(r1 - (m1 or 0), 2),
            }
        )
        if len(out) == 5:
            break
    return out


def _held(s) -> tuple[dict[str, float], dict[str, Instrument]]:
    b = book(s)
    qty: dict[str, float] = defaultdict(float)
    for lot in b.open_lots:
        qty[lot.isin] += lot.qty
    return dict(qty), b.instruments


def _dividend_history(p: _Prices, s, i: Instrument, today: date) -> dict | None:
    """Past ex-dates of this stock (from 2024): the day's move against the market, next to the
    dividend as a share of the price. 'Kept' is the move plus the dividend: zero when the price
    fell by exactly the dividend, above zero when it fell by less."""
    acts = s.scalars(
        select(CorporateAction).where(
            CorporateAction.isin == i.isin, CorporateAction.ex_date < today
        )
    ).all()
    divs = [(a.ex_date, dividend_per_share(a.subject)) for a in acts]
    divs = [(d, amt) for d, amt in divs if amt]
    if not divs:
        return None
    stock, _ = p.stock(i)
    times = [datetime(d.year, d.month, d.day, *EX_DATE_TIME, tzinfo=IST) for d, _ in divs]
    amounts = dict(divs)
    rows = []
    for r in es.reactions(times, p.days, stock, p.market):
        k = p.days.index(r.day)
        prev = stock[k - 1]
        amt = amounts.get(r.day)
        if not amt or not prev:
            continue
        yld = amt / prev * 100
        rows.append(
            {
                "ex_date": r.day.isoformat(),
                "amount": amt,
                "yield_pct": round(yld, 2),
                "excess_pct": r.excess_pct,
                "kept_pct": round(r.excess_pct + yld, 2),
            }
        )
    if not rows:
        return None
    return {
        "n": len(rows),
        "median_yield_pct": round(median(r["yield_pct"] for r in rows), 2),
        "median_kept_pct": round(median(r["kept_pct"] for r in rows), 2),
        "past": rows[-6:][::-1],
    }


def ahead(days: int = 30, mine: bool = True) -> dict:
    return _cached(("ahead", days, mine), lambda: _ahead(days, mine))


def _ahead(days: int, mine: bool) -> dict:
    today = today_ist()
    until = today + timedelta(days=days)
    with session() as s:
        qty, held_inst = _held(s)
        held = set(qty)
        p = _Prices(s)

        # results meetings announced for the window
        mq = (
            select(BoardMeeting, Instrument)
            .join(Instrument, Instrument.isin == BoardMeeting.isin)
            .where(
                BoardMeeting.meeting_date.between(today, until),
                Instrument.nse_symbol.is_not(None),
                Instrument.is_sme.is_(False),
            )
            .order_by(BoardMeeting.meeting_date, Instrument.mcap_cr.desc().nulls_last())
        )
        if mine:
            mq = mq.where(Instrument.isin.in_(held or {"-"}))
        meetings: dict[str, tuple[date, Instrument]] = {}
        for m, i in s.execute(mq).all():
            if is_results_meeting(m.purpose, m.description) and i.isin not in meetings:
                meetings[i.isin] = (m.meeting_date, i)

        isins = set(meetings) | held
        times = results_times(s, isins)
        ends: dict[str, list[date]] = defaultdict(list)
        for isin, end in s.execute(
            select(QuarterResult.isin, QuarterResult.period_end).where(
                QuarterResult.isin.in_(held or {"-"})
            )
        ).all():
            if end not in ends[isin]:
                ends[isin].append(end)

        # holdings with no meeting yet: estimate from their own past timing
        estimated: dict[str, tuple[dict, Instrument]] = {}
        for isin in held - set(meetings):
            i = held_inst.get(isin)
            if i is None or not i.nse_symbol:
                continue
            est = estimated_results(times.get(isin, []), ends.get(isin, []))
            if est and today <= date.fromisoformat(est["date"]) <= until:
                estimated[isin] = (est, i)

        priced = {
            e.isin: e
            for e in s.scalars(
                select(ExpectedMoveRecord).where(
                    ExpectedMoveRecord.isin.in_(isins or {"-"}),
                    ExpectedMoveRecord.as_of >= today - timedelta(days=3),
                )
            )
        }

        def result_item(i: Instrument, when: date, est: dict | None) -> dict:
            h = _history(p, i, times.get(i.isin, []))
            sm = h["summary"]
            q = qty.get(i.isin)
            value = q * h["last_close"] if q and h["last_close"] else None
            rng = sm["range"] if sm else None
            e = priced.get(i.isin)
            if e is not None and e.expiry < when:
                e = None  # options that expire before the results price nothing for them
            return {
                "kind": "results",
                "date": when.isoformat(),
                "days_away": (when - today).days,
                "estimated": est,
                "symbol": i.nse_symbol,
                "name": i.name,
                "industry": i.industry,
                "held": q is not None,
                "value_rs": round(value) if value else None,
                "at_stake_rs": round(value * sm["typical_pct"] / 100) if value and sm else None,
                "range_rs": [
                    round(value * rng["low_pct"] / 100),
                    round(value * rng["high_pct"] / 100),
                ]
                if value and rng
                else None,
                "summary": sm,
                "recent": [_reaction_dict(r) for r in h["reactions"][-4:][::-1]],
                "expected_move": {
                    "move_pct": e.move_pct,
                    "event_move_pct": e.event_move_pct,
                    "expiry": e.expiry.isoformat(),
                }
                if e
                else None,
                "peers": _peers(s, i.industry, i.isin, when),
            }

        results = [result_item(i, d, None) for d, i in meetings.values()]
        results += [
            result_item(i, date.fromisoformat(est["date"]), est) for est, i in estimated.values()
        ]
        results.sort(key=lambda r: (r["date"], not r["held"]))

        # ex-dates in the window
        aq = (
            select(CorporateAction, Instrument)
            .join(Instrument, Instrument.isin == CorporateAction.isin)
            .where(
                CorporateAction.ex_date.between(today, until),
                Instrument.nse_symbol.is_not(None),
                CorporateAction.series.in_(("EQ", "BE")),
            )
            .order_by(CorporateAction.ex_date, Instrument.mcap_cr.desc().nulls_last())
        )
        if mine:
            aq = aq.where(Instrument.isin.in_(held or {"-"}))
        actions = []
        for a, i in s.execute(aq).all():
            kind = es.action_kind(a.subject)
            amt = dividend_per_share(a.subject)
            stock, series = p.stock(i)
            last = series.values[-1] if series else None
            q = qty.get(i.isin)
            actions.append(
                {
                    "kind": kind,
                    "date": a.ex_date.isoformat(),
                    "days_away": (a.ex_date - today).days,
                    "last_day_to_buy": _last_day_to_buy(a.ex_date).isoformat(),
                    "symbol": i.nse_symbol,
                    "name": i.name,
                    "subject": a.subject,
                    "held": q is not None,
                    "amount": amt,
                    "yield_pct": round(amt / last * 100, 2) if amt and last else None,
                    "you_receive_rs": round(q * amt) if q and amt else None,
                    "history": _dividend_history(p, s, i, today) if kind == "dividend" else None,
                }
            )
        actions.sort(key=lambda r: (r["date"], not r["held"]))

    return {
        "from": today.isoformat(),
        "to": until.isoformat(),
        "mine": mine,
        "results": results,
        "actions": actions,
        "method": {
            "window": "the reaction day, against the Nifty fund",
            "range": f"{int(es.LOW_Q * 100)}th to {int(es.HIGH_Q * 100)}th percentile",
            "min_events": es.MIN_FOR_RANGE,
        },
    }


def event_types(since: date | None = None) -> dict:
    return _cached(("types", since), lambda: _event_types(since))


def _event_types(since: date | None) -> dict:
    """Every kind of filing on record and how prices took it the next session, against the
    market: the base rates any one company's event can be held against."""
    since = since or date(2026, 1, 1)
    with session() as s:
        rows = s.execute(
            select(
                Announcement.event_type,
                EventOutcome.ret_1d,
                EventOutcome.mkt_1d,
                EventOutcome.ret_5d,
                EventOutcome.mkt_5d,
            )
            .join(EventOutcome, EventOutcome.announcement_id == Announcement.id)
            .join(Instrument, Instrument.isin == Announcement.isin)
            .where(
                Announcement.filed_on >= since,
                Announcement.event_type.is_not(None),
                EventOutcome.ret_1d.is_not(None),
                Instrument.is_sme.is_(False),
                or_(Instrument.mcap_cr.is_(None), Instrument.mcap_cr >= 500),
            )
        ).all()
    by: dict[str, list[tuple[float, float | None]]] = defaultdict(list)
    for t, r1, m1, r5, m5 in rows:
        x5 = r5 - (m5 or 0) if r5 is not None else None
        by[t].append((r1 - (m1 or 0), x5))
    out = []
    for t, xs in by.items():
        if len(xs) < 30:
            continue
        d1 = [a for a, _ in xs]
        d5 = [b for _, b in xs if b is not None]
        out.append(
            {
                "event_type": t,
                "n": len(xs),
                "typical_pct": round(median(abs(x) for x in d1), 2),
                "median_pct": round(median(d1), 2),
                "up_share": round(sum(1 for x in d1 if x > 0) / len(d1), 2),
                "low_pct": round(es.quantile(d1, es.LOW_Q), 2),
                "high_pct": round(es.quantile(d1, es.HIGH_Q), 2),
                "after_5d_pct": round(median(d5), 2) if d5 else None,
            }
        )
    out.sort(key=lambda r: -r["typical_pct"])
    return {"since": since.isoformat(), "min_mcap_cr": 500, "types": out}
