"""Home: what the family needs to know today, starting from what it holds.

One call for the whole page: the portfolio at a glance, the holdings whose suggested action is not
"hold", the last week's filings from held companies, what is coming up for them, and the biggest
filings in the market for context. Everything here is assembled from the other read functions.
"""

from datetime import timedelta

from sqlalchemy import select

from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import Holding, Instrument
from financial_dashboard.db.session import session
from financial_dashboard.read import calendar, events, news_feed, portfolio, risk

MY_NEWS_DAYS = 7
COMING_UP_DAYS = 14
MARKET_DAYS = 3  # covers a weekend, when few companies file
MARKET_TOP = 5


def held() -> tuple[set[str], set[str]]:
    """ISINs and NSE symbols of every company the family holds."""
    with session() as s:
        rows = s.execute(
            select(Instrument.isin, Instrument.nse_symbol)
            .join(Holding, Holding.isin == Instrument.isin)
            .distinct()
        ).all()
    return {r.isin for r in rows}, {r.nse_symbol for r in rows if r.nse_symbol}


def home() -> dict:
    today = today_ist()
    isins, symbols = held()

    folio = None
    if isins:
        p = portfolio.portfolio()
        folio = {
            "totals": p["totals"],
            "attention": [
                {
                    "isin": x["isin"],
                    "symbol": x["symbol"],
                    "name": x["name"],
                    "action": x["action"],
                }
                for x in p["positions"]
                if x["action"]["code"] != "hold"
            ],
        }

    my_news = (
        events.events(today - timedelta(days=MY_NEWS_DAYS - 1), today, isins=isins) if isins else []
    )
    my_news.sort(key=lambda e: e["filed_at"], reverse=True)  # a feed: newest first

    coming = (
        calendar.upcoming(days=COMING_UP_DAYS, isins=isins, symbols=symbols)
        if isins
        else {"meetings": [], "corporate_actions": []}
    )

    market = events.events(
        today - timedelta(days=MARKET_DAYS - 1), today, mainboard_only=True, limit=MARKET_TOP
    )

    top_news = news_feed.feed(hours=24)["top"][:4]

    return {
        "today": today.isoformat(),
        "holds_anything": bool(isins),
        "portfolio": folio,
        "my_news": my_news,
        "coming_up": {
            "meetings": coming["meetings"],
            "corporate_actions": coming["corporate_actions"],
        },
        "market_top": market,
        "news_top": top_news,
        "mood": risk.market_mood(),
    }
