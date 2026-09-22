"""What the institutions did to the market today: FII and DII buying and selling.

NSE publishes one line each for foreign investors (FII/FPI) and domestic institutions (mutual
funds, insurers, pension money) after the close: what they bought, what they sold, and the
difference. It is the market's own supply and demand, in rupees, and it is the number most often
quoted when the market moves without any company news.

Only the latest day is served, so the history is ours to keep: collected every evening, one row
per day per category.
"""

import logging
from datetime import date, datetime

from financial_dashboard.collect.nse.client import NseClient

log = logging.getLogger(__name__)

# NSE's own labels, in the words the dashboard uses
CATEGORY = {"FII/FPI": "FII", "DII": "DII"}


def _crore(v: object) -> float | None:
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _day(v: object) -> date | None:
    try:
        return datetime.strptime(str(v).strip(), "%d-%b-%Y").date()
    except ValueError:
        return None


def parse(rows: list[dict]) -> list[dict]:
    """The API's rows as facts, in crore. Unknown categories are left out rather than guessed."""
    out = []
    for r in rows:
        category = CATEGORY.get((r.get("category") or "").strip())
        day = _day(r.get("date"))
        if not category or day is None:
            continue
        buy, sell, net = (_crore(r.get(k)) for k in ("buyValue", "sellValue", "netValue"))
        if buy is None or sell is None:
            continue
        out.append(
            {
                "date": day,
                "category": category,
                "buy_cr": buy,
                "sell_cr": sell,
                "net_cr": net if net is not None else round(buy - sell, 2),
            }
        )
    return out


def fetch() -> list[dict]:
    with NseClient() as c:
        rows = c.get_json("fii_dii")
    if not isinstance(rows, list):
        raise RuntimeError("NSE FII/DII: unexpected response")
    out = parse(rows)
    log.info("flows: %d rows", len(out))
    return out
