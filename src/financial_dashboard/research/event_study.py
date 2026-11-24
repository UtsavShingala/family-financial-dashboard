"""How a stock moved on its past results days, and the range that history gives for the next. Pure.

For each past results announcement:
- reaction day: the first session that could trade on it (score.moved.reaction_day: the same day
  when filed before the 3:30 PM close, else the next session)
- the move that day against the market (the Nifty fund) over the same day: the "excess" move,
  so a market-wide crash is not counted as a reaction to results
- the stock's normal daily swing before it (the standard deviation of its last 60 daily moves),
  which turns the move into "this many normal days" (z)
- the drift in the five sessions before (did it run up?) and the five after (did it follow through?)

The likely range for the next results is the 10th to 90th percentile of past z, times the
stock's swing today (its GARCH forecast): a calm stock's results move less than in a stormy
year, and z carries that over. It is a range for the size of the move, eight times in ten on
the record; nothing here says which way.
"""

import math
import re
from bisect import bisect_left
from dataclasses import dataclass
from datetime import date, datetime
from statistics import median

from financial_dashboard.score.moved import reaction_day

NORMAL_WINDOW = 60  # sessions of daily moves before the event that set its normal swing
DRIFT = 5  # sessions before and after
MIN_FOR_RANGE = 6  # fewer past events than this give no range: too few to say eight in ten
LOW_Q, HIGH_Q = 0.10, 0.90


@dataclass(frozen=True)
class Reaction:
    announced: datetime
    day: date  # reaction day
    stock_pct: float
    market_pct: float
    excess_pct: float  # stock minus market, the reaction
    normal_pct: float | None  # the stock's usual daily move before it
    z: float | None  # excess in normal days
    before_pct: float | None  # excess over the 5 sessions before the reaction day
    after_pct: float | None  # excess over the 5 sessions after it


def _pct(a: float | None, b: float | None) -> float | None:
    return (b / a - 1) * 100 if a and b else None


def reactions(
    announced: list[datetime],
    days: list[date],
    stock: list[float | None],
    market: list[float | None],
) -> list[Reaction]:
    """`days` is the session calendar (sorted), `stock` and `market` split-safe closes on it
    (None where the stock did not trade). Events whose reaction day or the day before has no
    price are skipped; so are two announcements on one reaction day (a revision)."""
    out: list[Reaction] = []
    seen: set[date] = set()
    for ts in sorted(announced):
        rday = reaction_day(ts, days)
        if rday is None or rday in seen:
            continue
        i = bisect_left(days, rday)
        if i == 0:
            continue
        s, m = _pct(stock[i - 1], stock[i]), _pct(market[i - 1], market[i])
        if s is None or m is None:
            continue
        seen.add(rday)
        moves = [
            math.log(stock[k] / stock[k - 1]) * 100
            for k in range(max(1, i - NORMAL_WINDOW), i)
            if stock[k] and stock[k - 1]
        ]
        normal = (
            math.sqrt(sum(x * x for x in moves) / len(moves) - (sum(moves) / len(moves)) ** 2)
            if len(moves) >= 20
            else None
        )
        excess = s - m

        def window(a: int, b: int) -> float | None:
            if a < 0 or b >= len(days):
                return None
            sp, mp = _pct(stock[a], stock[b]), _pct(market[a], market[b])
            return None if sp is None or mp is None else round(sp - mp, 2)

        out.append(
            Reaction(
                announced=ts,
                day=rday,
                stock_pct=round(s, 2),
                market_pct=round(m, 2),
                excess_pct=round(excess, 2),
                normal_pct=round(normal, 2) if normal else None,
                z=round(excess / normal, 2) if normal else None,
                before_pct=window(i - 1 - DRIFT, i - 1),
                after_pct=window(i, i + DRIFT),
            )
        )
    return out


def quantile(xs: list[float], q: float) -> float:
    """Linear-interpolated quantile (numpy's default), without numpy."""
    v = sorted(xs)
    pos = (len(v) - 1) * q
    lo = math.floor(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


@dataclass(frozen=True)
class Summary:
    n: int
    up: int  # excess above zero
    typical_pct: float  # median size of the excess move, either way
    low_pct: float | None  # 10th percentile of the excess move, as it happened
    high_pct: float | None  # 90th percentile
    times_normal: float | None  # median |z|: a results day is this many normal days
    z_low: float | None
    z_high: float | None
    before_pct: float | None  # median drift before
    after_pct: float | None  # median follow-through after


def summarise(rs: list[Reaction]) -> Summary | None:
    if not rs:
        return None
    ex = [r.excess_pct for r in rs]
    zs = [r.z for r in rs if r.z is not None]
    enough = len(rs) >= MIN_FOR_RANGE
    zenough = len(zs) >= MIN_FOR_RANGE
    before = [r.before_pct for r in rs if r.before_pct is not None]
    after = [r.after_pct for r in rs if r.after_pct is not None]
    return Summary(
        n=len(rs),
        up=sum(1 for x in ex if x > 0),
        typical_pct=round(median(abs(x) for x in ex), 2),
        low_pct=round(quantile(ex, LOW_Q), 2) if enough else None,
        high_pct=round(quantile(ex, HIGH_Q), 2) if enough else None,
        times_normal=round(median(abs(z) for z in zs), 1) if zs else None,
        z_low=round(quantile(zs, LOW_Q), 2) if zenough else None,
        z_high=round(quantile(zs, HIGH_Q), 2) if zenough else None,
        before_pct=round(median(before), 2) if before else None,
        after_pct=round(median(after), 2) if after else None,
    )


def likely_range(s: Summary | None, normal_now_pct: float | None) -> tuple[float, float] | None:
    """The range for the next results day's excess move: past z quantiles times today's swing,
    else the past moves as they were, else nothing."""
    if s is None:
        return None
    if s.z_low is not None and s.z_high is not None and normal_now_pct:
        return round(s.z_low * normal_now_pct, 1), round(s.z_high * normal_now_pct, 1)
    if s.low_pct is not None and s.high_pct is not None:
        return round(s.low_pct, 1), round(s.high_pct, 1)
    return None


def same_quarter(times: list[datetime], gap_days: int = 20) -> list[datetime]:
    """One time per results event: filings within `gap_days` of each other are one quarter's
    (standalone, consolidated, revisions), and the earliest is when the news came out. Pure."""
    out: list[datetime] = []
    for t in sorted(times):
        if out and (t - out[-1]).days < gap_days:
            continue
        out.append(t)
    return out


_AMOUNT = re.compile(r"(?:Rs\.?|Re\.?|₹)\s*([0-9]+(?:\.[0-9]+)?)\s*(?:/-)?\s*Per\s+Share", re.I)


def dividend_amount(subject: str | None) -> float | None:
    """Rupees per share in an NSE dividend subject, summing parts ("Final Dividend - Rs 5 Per
    Share And Special Dividend - Rs 2 Per Share" is 7). None when it is not a dividend."""
    text = subject or ""
    if "divid" not in text.lower():
        return None
    parts = [float(x) for x in _AMOUNT.findall(text)]
    return round(sum(parts), 2) if parts else None


def action_kind(subject: str | None) -> str:
    t = (subject or "").lower()
    if "divid" in t:
        return "dividend"
    if "bonus" in t:
        return "bonus"
    if "split" in t or "sub-division" in t or "subdivision" in t:
        return "split"
    if "rights" in t:
        return "rights"
    if "buy back" in t or "buyback" in t:
        return "buyback"
    return "other"


__all__ = [
    "Reaction",
    "Summary",
    "action_kind",
    "dividend_amount",
    "likely_range",
    "quantile",
    "reactions",
    "same_quarter",
    "summarise",
]
