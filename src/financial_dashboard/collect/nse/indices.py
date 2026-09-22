"""Who is in which NSE index, from the published constituent lists.

One CSV per index, the same shape as the industry list (Company Name, Industry, Symbol, Series,
ISIN Code). Membership is what lets the rest of the dashboard say "Nifty 50 only" instead of
showing every listed company; the sector indexes are left out because the industry column already
answers that question, and each extra file is another thing that can break.
"""

import csv
import io
import logging

from financial_dashboard.collect.nse.client import NseClient

log = logging.getLogger(__name__)

BASE = "https://nsearchives.nseindia.com/content/indices/"

# key -> (label, file). Order is how the pickers list them: broadest first.
INDEXES: dict[str, tuple[str, str]] = {
    "nifty50": ("Nifty 50", "ind_nifty50list.csv"),
    "next50": ("Nifty Next 50", "ind_niftynext50list.csv"),
    "nifty100": ("Nifty 100", "ind_nifty100list.csv"),
    "nifty200": ("Nifty 200", "ind_nifty200list.csv"),
    "nifty500": ("Nifty 500", "ind_nifty500list.csv"),
    "midcap150": ("Nifty Midcap 150", "ind_niftymidcap150list.csv"),
    "smallcap250": ("Nifty Smallcap 250", "ind_niftysmallcap250list.csv"),
    "total": ("Nifty Total Market", "ind_niftytotalmarket_list.csv"),
}


def parse(data: bytes) -> dict[str, str]:
    """ISIN -> NSE symbol. Raises if NSE changes the columns, rather than writing nonsense."""
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    if not rows or not {"ISIN Code", "Symbol"} <= set(rows[0]):
        raise ValueError("NSE index list changed: no 'ISIN Code' / 'Symbol' columns")
    return {
        r["ISIN Code"].strip(): r["Symbol"].strip()
        for r in rows
        if r["ISIN Code"].strip() and r["Symbol"].strip()
    }


def fetch_all() -> dict[str, dict[str, str]]:
    """Every index we track -> its members. An index that fails is skipped, not fatal: the
    others are still worth storing, and the job reports which ones came back."""
    out: dict[str, dict[str, str]] = {}
    with NseClient() as c:
        for key, (label, name) in INDEXES.items():
            data = c.get_bytes(BASE + name)
            if not data:
                log.warning("index %s: no file", key)
                continue
            try:
                members = parse(data)
            except ValueError as e:
                log.warning("index %s: %s", key, e)
                continue
            log.info("index %s (%s): %d members", key, label, len(members))
            out[key] = members
    return out
