"""Who owns the company, quarter by quarter, from NSE's shareholding pattern filings.

Every listed company must file, each quarter, how much of it the promoters hold and how much the
public holds. The level matters less than the direction: promoters selling down their own company
is one of the few warning signs that does not come from the price, and promoters buying more is
the opposite.

One call returns about five years of quarters for a company.
"""

import logging
from datetime import date, datetime

from financial_dashboard.collect.nse.client import NseClient

log = logging.getLogger(__name__)


def _pct(v: object) -> float | None:
    try:
        f = float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    return f if 0 <= f <= 100 else None


def _day(v: object) -> date | None:
    # NSE writes the month in capitals ("30-JUN-2026"); strptime matches month names whatever
    # their case, so only the value is normalised, never the format
    for fmt in ("%d-%b-%Y", "%d-%B-%Y"):
        try:
            return datetime.strptime(str(v).strip(), fmt).date()
        except ValueError:
            continue
    return None


def parse(rows: list[dict], isin: str) -> list[dict]:
    """One row per quarter end. Quarters without a promoter figure are left out, not guessed."""
    out: dict[date, dict] = {}
    for r in rows:
        day = _day(r.get("date"))
        promoter = _pct(r.get("pr_and_prgrp"))
        if day is None or promoter is None:
            continue
        # a quarter can be filed twice, the second time as a revision: the later row wins
        out[day] = {
            "isin": isin,
            "as_of": day,
            "promoter_pct": promoter,
            "public_pct": _pct(r.get("public_val")),
            "trusts_pct": _pct(r.get("employeeTrusts")),
        }
    return sorted(out.values(), key=lambda x: x["as_of"])


def fetch(symbol: str, isin: str, client: NseClient) -> list[dict]:
    rows = client.get_json("shareholding", {"index": "equities", "symbol": symbol})
    if not isinstance(rows, list):
        log.warning("shareholding %s: unexpected response", symbol)
        return []
    return parse(rows, isin)
