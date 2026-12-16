"""Read-only data routes. Every handler is one call into financial_dashboard.read."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from financial_dashboard.api.auth import require_user
from financial_dashboard.classify.stage1 import event_types
from financial_dashboard.core.time import today_ist
from financial_dashboard.read import (
    ahead,
    brief,
    calendar,
    events,
    flows,
    forecast,
    health,
    home,
    movers,
    news_feed,
    search,
    stock,
    track_record,
    universe,
)

router = APIRouter(prefix="/api", tags=["data"], dependencies=[Depends(require_user)])


def _check_index(key: str | None) -> None:
    """One shared filter across the list pages, so a typo fails loudly instead of silently
    showing everything."""
    if not universe.is_valid(key):
        raise HTTPException(status_code=400, detail=f"unknown index {key!r}")


def _scope(index: str | None, mine: bool) -> tuple[set[str] | None, set[str] | None]:
    """Which companies a list page shows, as (ISINs, NSE symbols); None means every company.

    The index filter and "My stocks" combine: both on means the family's holdings that are in
    that index."""
    _check_index(index)
    isins, symbols = universe.isins(index), universe.symbols(index)
    if mine:
        held_isins, held_symbols = home.held()
        isins = held_isins if isins is None else isins & held_isins
        symbols = held_symbols if symbols is None else symbols & held_symbols
    return isins, symbols


@router.get("/brief")
def weekly_brief() -> dict:
    """The family's week: holdings against the Nifty fund, movers, filings, dividends, next week."""
    return brief.weekly()


@router.get("/research/rules")
def rule_record() -> dict:
    """How often each price warning was right on 2021-2026 history, against the base rate."""
    return track_record.latest() or {"summary": {}, "rows": [], "params": None}


@router.get("/research/forecast")
def forecast_lab() -> dict:
    """Neural networks against simple methods, on days none of them had seen."""
    return forecast.latest() or {"params": None}


@router.get("/home")
def home_page() -> dict:
    """Home: the portfolio at a glance, what needs a look, news and dates for held companies."""
    return home.home()


@router.get("/news")
def news(
    topic: str | None = None,
    sector: str | None = None,
    hours: int = Query(48, ge=6, le=168),
) -> dict:
    """Headlines merged across outlets, the sectors they touch, and the market signals in them."""
    return news_feed.feed(hours=hours, topic=topic or None, sector=sector or None)


@router.get("/flows")
def market_flows() -> dict:
    """What foreign and domestic institutions bought and sold across the market."""
    return flows.flows()


@router.get("/indexes")
def indexes() -> dict:
    """The index filter's options, shared by every list page."""
    return {"indexes": universe.choices()}


@router.get("/movers")
def movers_page(
    window: str = Query("1d"),
    limit: int = Query(movers.LIMIT, ge=5, le=50),
    index: str | None = None,
) -> dict:
    """Best and worst performing stocks over a window, with the filing behind each one."""
    if window not in movers.WINDOWS:
        raise HTTPException(status_code=400, detail=f"window must be one of {list(movers.WINDOWS)}")
    _check_index(index)
    return movers.leaders(window=window, limit=limit, index=index)


@router.get("/today")
def today(
    day: date | None = None,
    type: str | None = None,
    revisions: bool = False,
    mainboard: bool = False,
    index: str | None = None,
    mine: bool = False,
) -> dict:
    isins, _ = _scope(index, mine)
    d = day or today_ist()
    rows = events.events(
        d,
        d,
        event_type=type,
        include_revisions=revisions,
        mainboard_only=mainboard,
        isins=isins,
    )
    return {"day": d.isoformat(), "count": len(rows), "events": rows}


@router.get("/week")
def week(
    days: int = Query(7, ge=1, le=31),
    type: str | None = None,
    mainboard: bool = True,
    limit: int = Query(40, ge=1, le=200),
    end: date | None = None,
    index: str | None = None,
    mine: bool = False,
) -> dict:
    """The 'worth a look' list: most material filings of the last N days, mainboard by default."""
    isins, _ = _scope(index, mine)
    e = end or today_ist()
    s = e - timedelta(days=days - 1)
    rows = events.events(s, e, event_type=type, mainboard_only=mainboard, limit=limit, isins=isins)
    return {"from": s.isoformat(), "to": e.isoformat(), "count": len(rows), "events": rows}


@router.get("/stock/{symbol}")
def stock_page(symbol: str) -> dict:
    data = stock.stock_page(symbol)
    if data is None:
        raise HTTPException(status_code=404, detail=f"no instrument matches {symbol!r}")
    return data


@router.get("/results")
def results(
    days: int = Query(14, ge=1, le=60),
    results_only: bool = False,
    index: str | None = None,
    mine: bool = False,
) -> dict:
    isins, symbols = _scope(index, mine)
    return calendar.upcoming(days=days, results_only=results_only, isins=isins, symbols=symbols)


@router.get("/ahead")
def coming_up(days: int = Query(60, ge=7, le=120), mine: bool = True) -> dict:
    """Results and ex-dates ahead, each with how this stock moved on the same event before."""
    return ahead.ahead(days=days, mine=mine)


@router.get("/event-types")
def event_type_rates() -> dict:
    """How prices took each kind of filing since Jan 2026: the base rates."""
    return ahead.event_types()


@router.get("/search")
def search_instruments(q: str = Query("", max_length=60)) -> dict:
    return {"q": q, "results": search.search(q)}


@router.get("/status")
def status() -> dict:
    """Can the data be trusted right now? Data checks and the last run of every job."""
    return health.status()


@router.get("/event-types")
def list_event_types() -> dict:
    return {"event_types": event_types()}
