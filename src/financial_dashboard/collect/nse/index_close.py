"""Every NSE index's close for one day, with its P/E, P/B and dividend yield (about 170 rows).

One small CSV on nsearchives per session. It gives the Nifty 500 as a proper yardstick (the
index fund NIFTYBEES covers only the Nifty 50) and the market's own valuation per index.
"""

import csv
import io
from datetime import date, datetime

from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.core.routes import route


def fetch(day: date, client: NseClient | None = None) -> bytes | None:
    """The file for `day`, or None when NSE has none (a holiday, or not published yet)."""
    own = client is None
    client = client or NseClient()
    try:
        return client.get_bytes(
            route("archives", "index_close").format(ddmmyyyy=day.strftime("%d%m%Y"))
        )
    finally:
        if own:
            client.close()


def _num(text: str) -> float | None:
    t = (text or "").strip().replace(",", "")
    if t in ("", "-", "NA"):
        return None
    try:
        return float(t)
    except ValueError:
        return None


def parse(data: bytes, day: date) -> list[dict]:
    """Rows dated `day` only: a file that holds another day's data (as on a holiday) gives none."""
    out = []
    for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig", errors="replace"))):
        name = (r.get("Index Name") or "").strip()
        try:
            when = datetime.strptime((r.get("Index Date") or "").strip(), "%d-%m-%Y").date()
        except ValueError:
            continue
        close = _num(r.get("Closing Index Value", ""))
        if not name or when != day or close is None:
            continue
        out.append(
            {
                "index_name": name[:80],
                "date": when,
                "open": _num(r.get("Open Index Value", "")),
                "high": _num(r.get("High Index Value", "")),
                "low": _num(r.get("Low Index Value", "")),
                "close": close,
                "turnover_cr": _num(r.get("Turnover (Rs. Cr.)", "")),
                "pe": _num(r.get("P/E", "")),
                "pb": _num(r.get("P/B", "")),
                "div_yield": _num(r.get("Div Yield", "")),
            }
        )
    return out
