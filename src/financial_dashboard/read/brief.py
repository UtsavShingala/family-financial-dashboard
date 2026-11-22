"""The weekly brief: the family's week in one page, assembled from facts already on record.

No model writes it. Every line is a number or a filing with its source: how the holdings moved
against the Nifty fund, which of them moved most and the filing behind it, what the companies
filed, dividends earned, what is due next week, and the market's own week.
"""

import time
from datetime import timedelta

from financial_dashboard.core.time import today_ist
from financial_dashboard.db.session import session
from financial_dashboard.read import calendar, events, flows, home, news_feed, portfolio, risk
from financial_dashboard.read.events import display_symbol

WEEK_SESSIONS = 5
MOVERS = 3
FILINGS = 10
STORIES = 6
CACHE_S = 600
_cache: dict = {}


def _week_moves(rows) -> list[dict]:
    """Each holding's move over the last five sessions, from its split-safe price series."""
    out = []
    with session() as s:
        for i in rows:
            series = portfolio.series_for(s, i)
            if len(series.days) <= WEEK_SESSIONS:
                continue
            now, then = series.values[-1], series.values[-1 - WEEK_SESSIONS]
            if then:
                out.append(
                    {
                        "isin": i.isin,
                        "symbol": display_symbol(i),
                        "name": i.name,
                        "pct": round((now / then - 1) * 100, 2),
                        "from": series.days[-1 - WEEK_SESSIONS].isoformat(),
                        "to": series.days[-1].isoformat(),
                    }
                )
    return sorted(out, key=lambda m: m["pct"])


def weekly() -> dict:
    today = today_ist()
    hit = _cache.get(today)
    if hit and time.monotonic() - hit[0] < CACHE_S:
        return hit[1]
    start = today - timedelta(days=6)
    isins, symbols = home.held()

    p = portfolio.portfolio()
    perf = portfolio.performance()
    week = next((x for x in perf.get("periods", []) if x["key"] == "1w"), None)
    with session() as s:
        b = portfolio.book(s)
        instruments = [b.instruments[isin] for isin in {lot.isin for lot in b.open_lots}]
    moves = _week_moves(instruments)

    filings = events.events(start, today, isins=isins, limit=60) if isins else []
    filed_by = {}
    for e in filings:
        filed_by.setdefault(e.get("symbol"), []).append(e)

    def mover(m: dict) -> dict:
        news = [
            {
                "line": (e.get("news") or {}).get("line") or e.get("headline"),
                "url": e.get("pdf_url"),
            }
            for e in filed_by.get(m["symbol"], [])[:2]
        ]
        return m | {"filings": news}

    ahead = (
        calendar.upcoming(days=7, isins=isins, symbols=symbols)
        if isins
        else {"meetings": [], "corporate_actions": []}
    )
    divs = [
        d for d in p.get("dividends", []) if start.isoformat() <= d["ex_date"] <= today.isoformat()
    ]
    f = flows.flows()
    stories = news_feed.feed(hours=168)["top"][:STORIES]

    out = {
        "from": start.isoformat(),
        "to": today.isoformat(),
        "portfolio": {
            "value": p["totals"]["value"],
            "week_pct": week["pct"] if week else None,
            "bench_week_pct": week["benchmark_pct"] if week else None,
            "benchmark": (perf.get("benchmark") or {}).get("name"),
            "holdings": p["totals"]["positions"],
        },
        "best": [mover(m) for m in reversed(moves[-MOVERS:])],
        "worst": [mover(m) for m in moves[:MOVERS]],
        "filings": filings[:FILINGS],  # already ranked by how much each matters to its company
        "filings_total": len(filings),
        "dividends": divs,
        "dividends_total": round(sum(d["amount"] for d in divs), 2),
        "ahead": {
            "meetings": ahead["meetings"],
            "corporate_actions": ahead["corporate_actions"],
        },
        "market": {
            "flows_5d": f.get("net_5d", {}),
            "flows_as_of": f.get("as_of"),
            "mood": risk.market_mood(),
            "stories": stories,
        },
    }
    _cache.clear()
    _cache[today] = (time.monotonic(), out)
    return out
