"""Each company's industry, from NSE's Nifty Total Market member list.

BSE's scrip master has an INDUSTRY column but sends it empty for every company (checked
2026-09-22), so industries come from NSE instead: one CSV of about 750 companies, which together
make up nearly all of the market's value, each tagged with one of NSE's 22 macro industries
("Financial Services", "Capital Goods", ...). Smaller companies stay without an industry.
"""

import csv
import io
import logging

from financial_dashboard.collect.nse.client import NseClient

log = logging.getLogger(__name__)

TOTAL_MARKET_CSV = "https://nsearchives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv"


def parse(data: bytes) -> dict[str, str]:
    """ISIN -> industry. Raises if NSE changes the columns, rather than writing nonsense."""
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    if not rows or not {"ISIN Code", "Industry"} <= set(rows[0]):
        raise ValueError("NSE index list changed: no 'ISIN Code' / 'Industry' columns")
    return {
        r["ISIN Code"].strip(): r["Industry"].strip()
        for r in rows
        if r["ISIN Code"].strip() and r["Industry"].strip()
    }


def fetch() -> dict[str, str]:
    with NseClient() as c:
        data = c.get_bytes(TOTAL_MARKET_CSV)
    if not data:
        raise RuntimeError("NSE total market list not available")
    out = parse(data)
    log.info("industry: %d companies", len(out))
    return out
