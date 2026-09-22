"""Best and worst performing stocks over a window, with the news behind them.

The return is the product of close / prev_close over the window, not last close divided by first
close. NSE adjusts PREV_CLOSE on the ex-date of a split or bonus, so chaining the daily returns is
the only way a 1:10 split does not show up as a 90% crash. Same arithmetic as the portfolio's
performance page.

A leaderboard is only as good as what it leaves out: without a filter the top of every list is
penny stocks on circuit. So the universe is the EQ series only (no SME, no trade-to-trade), with a
median daily turnover above MIN_TURNOVER_CR and prices on most of the window's sessions.
"""

import time
from datetime import date, timedelta

from sqlalchemy import select, text

from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import Holding, Instrument
from financial_dashboard.db.session import session
from financial_dashboard.read import events as events_read
from financial_dashboard.read import universe

# key -> (label, calendar days back)
WINDOWS: dict[str, tuple[str, int]] = {
    "1d": ("1 day", 1),
    "1w": ("1 week", 7),
    "1m": ("1 month", 30),
    "3m": ("3 months", 91),
    "6m": ("6 months", 182),
    "1y": ("1 year", 365),
    "2y": ("2 years", 730),
    "3y": ("3 years", 1095),
    "5y": ("5 years", 1826),
}

MIN_TURNOVER_CR = 1.0  # median day; below this the move is a handful of trades
MIN_SESSION_SHARE = 0.6  # a stock that barely traded in the window is not a mover
# The widest price band on the EQ series is 20% a day. A bigger one-day move means the file's
# PREV_CLOSE was not adjusted for a split, a demerger or a consolidation, so the window return is
# arithmetic, not a real gain. Those rows are set aside and counted, never shown as movers.
MAX_DAY_MOVE = 0.30
NEWS_DAYS = 30  # the filing that explains a move is a recent one, whatever the window
LIMIT = 15
CACHE_S = 600

_cache: dict[tuple, tuple[float, dict]] = {}

LEADERS_SQL = text("""
WITH win AS (
    SELECT symbol,
           count(*) AS sessions,
           exp(sum(ln(close / prev_close))) AS growth,
           max(abs(ln(close / prev_close))) AS max_day,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY turnover_lacs) AS med_turnover_lacs,
           avg(deliv_pct) AS deliv_pct
      FROM daily_bar
     WHERE series = 'EQ' AND date > :start AND date <= :end
       AND close > 0 AND prev_close > 0
     GROUP BY symbol
)
SELECT w.symbol, w.sessions, w.growth, w.med_turnover_lacs, w.deliv_pct,
       w.max_day > :max_day_ln AS suspect,
       b.close, i.isin, i.name, i.industry
  FROM win w
  JOIN daily_bar b ON b.symbol = w.symbol AND b.date = :end
  JOIN instrument i ON i.nse_symbol = w.symbol
 WHERE w.sessions >= :min_sessions
   AND w.med_turnover_lacs >= :min_turnover_lacs
   AND i.isin LIKE 'INE%'
""")


def _sessions_between(s, start: date, end: date) -> list[date]:
    rows = s.execute(
        text("SELECT DISTINCT date FROM daily_bar WHERE date > :a AND date <= :b ORDER BY date"),
        {"a": start, "b": end},
    ).all()
    return [r[0] for r in rows]


def _held_isins(s) -> set[str]:
    return set(
        s.scalars(select(Instrument.isin).join(Holding, Holding.isin == Instrument.isin)).all()
    )


def _news_for(isins: set[str], end: date) -> dict[str, dict]:
    """The most material filing per company in the last NEWS_DAYS, keyed by symbol."""
    if not isins:
        return {}
    rows = events_read.events(end - timedelta(days=NEWS_DAYS - 1), end, isins=isins)
    out: dict[str, dict] = {}
    for e in rows:  # already sorted most material first
        if e["symbol"] and e["symbol"] not in out:
            out[e["symbol"]] = e
    return out


def _row(r, held: set[str]) -> dict:
    return {
        "symbol": r.symbol,
        "isin": r.isin,
        "name": r.name or r.symbol,
        "industry": r.industry,
        "pct": round((r.growth - 1) * 100, 2),
        "close": round(r.close, 2) if r.close else None,
        "turnover_cr": round((r.med_turnover_lacs or 0) / 100, 2),
        "deliv_pct": round(r.deliv_pct, 1) if r.deliv_pct is not None else None,
        "sessions": r.sessions,
        "held": bool(r.isin and r.isin in held),
        "news": None,
    }


def _sectors(rows: list[dict]) -> list[dict]:
    """How each industry did: the middle stock of the sector, not its average, which one
    ten-bagger would otherwise carry."""
    by: dict[str, list[float]] = {}
    for r in rows:
        if r["industry"]:
            by.setdefault(r["industry"], []).append(r["pct"])
    out = []
    for name, pcts in by.items():
        if len(pcts) < 3:  # three stocks is the least that can stand for a sector
            continue
        ordered = sorted(pcts)
        mid = len(ordered) // 2
        median = ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
        out.append(
            {
                "industry": name,
                "median_pct": round(median, 2),
                "count": len(pcts),
                "up": sum(1 for p in pcts if p > 0),
            }
        )
    out.sort(key=lambda x: -x["median_pct"])
    return out


def windows(first_day: date | None, last_day: date | None) -> list[dict]:
    """Every window, each marked with whether the price history goes back far enough."""
    have = (last_day - first_day).days if first_day and last_day else 0
    return [
        {"key": k, "label": label, "days": days, "available": days <= have}
        for k, (label, days) in WINDOWS.items()
    ]


def leaders(window: str = "1d", limit: int = LIMIT, index: str | None = None) -> dict:
    key = (window, limit, index or universe.ALL)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_S:
        return hit[1]
    out = _leaders(window, limit, index)
    _cache[key] = (time.monotonic(), out)
    return out


def _leaders(window: str, limit: int, index: str | None = None) -> dict:
    label, days = WINDOWS.get(window, WINDOWS["1d"])
    with session() as s:
        span = s.execute(text("SELECT min(date), max(date) FROM daily_bar")).one()
        first_day, last_day = span[0], span[1]
        if last_day is None:
            return {
                "window": window,
                "label": label,
                "index": index or universe.ALL,
                "indexes": universe.choices(),
                "windows": windows(None, None),
                "gainers": [],
                "losers": [],
                "sectors": [],
            }
        end = min(last_day, today_ist())
        start = end - timedelta(days=days)
        sessions = _sessions_between(s, start, end)
        if window == "1d" and sessions:
            start = sessions[-1] - timedelta(days=1)  # the last session against the one before it
            sessions = _sessions_between(s, start, end)

        rows = s.execute(
            LEADERS_SQL,
            {
                "start": start,
                "end": end,
                "min_sessions": max(1, int(len(sessions) * MIN_SESSION_SHARE)),
                "min_turnover_lacs": MIN_TURNOVER_CR * 100,
                "max_day_ln": MAX_DAY_MOVE,
            },
        ).all()
        held = _held_isins(s)

    members = universe.isins(index)
    if members is not None:
        rows = [r for r in rows if r.isin in members]
    set_aside = sum(1 for r in rows if r.suspect)
    ranked = sorted((_row(r, held) for r in rows if not r.suspect), key=lambda x: -x["pct"])
    gainers, losers = ranked[:limit], ranked[-limit:][::-1]
    news = _news_for({r["isin"] for r in gainers + losers if r["isin"]}, end)
    for r in gainers + losers:
        r["news"] = news.get(r["symbol"])

    return {
        "window": window,
        "label": label,
        "index": index or universe.ALL,
        "index_label": universe.label(index),
        "indexes": universe.choices(),
        "windows": windows(first_day, last_day),
        "from": (sessions[0] if sessions else start).isoformat(),
        "to": end.isoformat(),
        "sessions": len(sessions),
        "universe": len(ranked),
        "set_aside": set_aside,
        "min_turnover_cr": MIN_TURNOVER_CR,
        "news_days": NEWS_DAYS,
        "gainers": gainers,
        "losers": losers,
        "sectors": _sectors(ranked),
    }
