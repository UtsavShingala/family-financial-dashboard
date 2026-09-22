"""Per-company valuation and profitability, from BSE's own company header.

BSE publishes, for every scrip, what the market is paying for the company (P/E, P/B) and what
the company earns (EPS, return on equity, operating and net margin), plus its market value. That
is the missing half of the dashboard: until now every judgement came from price alone, and price
alone cannot say whether a company is expensive.

Indian groups report both standalone and consolidated numbers. Consolidated includes the
subsidiaries, so it is the truer picture and is preferred field by field; BSE sends 0 or null for
a figure it does not have, and each of these is a ratio that is never really zero, so a zero is
read as missing.
"""

import logging
from typing import Any

from financial_dashboard.core.http import Client
from financial_dashboard.core.routes import route

log = logging.getLogger(__name__)

REFERER = "https://www.bseindia.com/"


def number(v: Any) -> float | None:
    """BSE sends numbers as strings with commas, and missing as "", null or 0."""
    if v is None:
        return None
    try:
        f = float(str(v).replace(",", "").strip())
    except ValueError:
        return None
    return f if f != 0 else None


def parse_header(d: dict) -> dict:
    """The header JSON as facts. Pure, so the choice between the two bases is testable."""

    def pick(key: str) -> float | None:
        # consolidated first: it counts the subsidiaries most of these companies run
        return number(d.get(f"Con{key}")) or number(d.get(key))

    return {
        "basis": "consolidated" if number(d.get("ConEPS")) else "standalone",
        "eps": pick("EPS"),
        "pe": pick("PE"),
        "pb": pick("PB"),
        "roe": pick("ROE"),
        "opm": pick("OPM"),
        "npm": pick("NPM"),
        "face_value": number(d.get("FaceVal")),
        "bse_sector": (d.get("Sector") or "").strip() or None,
        "bse_industry": (d.get("IndustryNew") or d.get("Industry") or "").strip() or None,
    }


def parse_trading(d: dict) -> dict:
    """Market value, from the same page's trading block. In crore already."""
    return {"mcap_cr": number(d.get("MktCapFull")), "mcap_ff_cr": number(d.get("MktCapFF"))}


def fetch(scrip_code: str, client: Client | None = None) -> dict | None:
    """Both blocks for one scrip, or None when BSE has nothing for it."""
    own = client is None
    client = client or Client(referer=REFERER)
    try:
        head = client.get(
            route("bse", "header"), params={"quotetype": "EQ", "scripcode": scrip_code}
        )
        if head.status_code != 200 or "json" not in head.headers.get("content-type", ""):
            log.warning("fundamentals %s: header %s", scrip_code, head.status_code)
            return None
        out = parse_header(head.json())
        trade = client.get(
            route("bse", "trading"), params={"flag": "", "quotetype": "EQ", "scripcode": scrip_code}
        )
        if trade.status_code == 200 and "json" in trade.headers.get("content-type", ""):
            out |= parse_trading(trade.json())
        return out
    finally:
        if own:
            client.close()
