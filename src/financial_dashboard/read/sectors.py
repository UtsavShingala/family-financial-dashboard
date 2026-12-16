"""The portfolio by sector: how much is in each, and how your part moved next to the sector.

The sector's own move is its middle stock over the window, taken from the Movers page's
calculation, so the two pages cannot disagree. Yours is the holdings in that sector as one basket,
weighted by value, over the same days.
"""

from datetime import date, timedelta

from financial_dashboard.db.session import session
from financial_dashboard.normalise import sectors as norm_sectors
from financial_dashboard.portfolio.performance import basket_return
from financial_dashboard.read import movers
from financial_dashboard.read.events import display_symbol
from financial_dashboard.read.portfolio import benchmark_series, book, series_for

WINDOWS = ("1d", "1w", "1m", "3m", "1y")
UNKNOWN = "Sector not known"


def group(rows: list[dict]) -> list[dict]:
    """Holdings ({symbol, sector, value}) by sector, largest first, the unknown last. Pure."""
    total = sum(r["value"] or 0 for r in rows)
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["sector"] or UNKNOWN, []).append(r)
    out = []
    for name, held in by.items():
        value = sum(r["value"] or 0 for r in held)
        held = sorted(held, key=lambda r: -(r["value"] or 0))
        out.append(
            {
                "sector": name,
                "value": round(value, 2),
                "weight_pct": round(value / total * 100, 1) if total else None,
                "count": len(held),
                "symbols": [r["symbol"] for r in held],
            }
        )
    out.sort(key=lambda x: (x["sector"] == UNKNOWN, -x["value"]))
    return out


def by_sector(window: str = "1m", owner: str | None = None) -> dict:
    window = window if window in WINDOWS else "1m"
    market = movers.leaders(window)
    moves = {x["industry"]: x for x in market["sectors"]}
    filed = norm_sectors.load()
    with session() as s:
        b = book(s, owner)
        series = {isin: series_for(s, i) for isin, i in b.instruments.items()}
        days = benchmark_series(s).days
    sector = {
        isin: norm_sectors.sector_of(isin, i.name, i.industry) for isin, i in b.instruments.items()
    }
    rows = []
    for isin in dict.fromkeys(lot.isin for lot in b.open_lots):
        qty = sum(x.qty for x in b.open_lots if x.isin == isin)
        sr = series[isin]
        rows.append(
            {
                "symbol": display_symbol(b.instruments[isin]),
                "sector": sector[isin],
                "value": qty * sr.values[-1] if sr else None,
            }
        )
    out = group(rows)
    if market.get("from"):
        first, end = date.fromisoformat(market["from"]), date.fromisoformat(market["to"])
        # the window's return starts from the close before its first session
        start = max((d for d in days if d < first), default=first - timedelta(days=1))
        for g in out:
            lots = [x for x in b.open_lots if (sector[x.isin] or UNKNOWN) == g["sector"]]
            g["yours_pct"] = basket_return(lots, series, start, end)["pct"]
            m = moves.get(g["sector"])
            g["sector_pct"] = m["median_pct"] if m else None
            g["sector_count"] = m["count"] if m else 0
            g["sector_up"] = m["up"] if m else 0
    return {
        "owner": owner,
        "window": window,
        "label": market["label"],
        "windows": [w for w in market["windows"] if w["key"] in WINDOWS],
        "from": market.get("from"),
        "to": market.get("to"),
        "sectors": out,
        "holdings": len(rows),
        # sectors filled in by hand and marked as a judgement call
        "to_check": [
            {"symbol": e.symbol, "sector": e.sector, "like": e.like}
            for isin, e in filed.items()
            if e.check and sector.get(isin) == e.sector
        ],
    }
