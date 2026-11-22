"""NSE's list of ticker renames (ZOMATO -> ETERNAL on 9 Apr 2025, and about a thousand more).

One small CSV on nsearchives: NAME OF THE COMPANY, OLD SYMBOL, NEW SYMBOL, EFFECTIVE DATE. It lets
a company's price history be followed back through its old symbols.
"""

import csv
import io
from datetime import date, datetime

from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.core.routes import route


def fetch(client: NseClient | None = None) -> bytes | None:
    own = client is None
    client = client or NseClient()
    try:
        return client.get_bytes(route("archives", "symbol_changes"))
    finally:
        if own:
            client.close()


def parse(data: bytes) -> list[dict]:
    """Rows with both symbols and a readable date; the rest is skipped."""
    text = data.decode("utf-8-sig", errors="replace")
    out = []
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 4 or row[1].strip().upper() == "OLD SYMBOL":
            continue
        company, old, new, when = (x.strip() for x in row[:4])
        try:
            changed_on = datetime.strptime(when, "%d-%b-%Y").date()
        except ValueError:
            continue
        if old and new and old != new:
            out.append(
                {
                    "old_symbol": old.upper()[:20],
                    "new_symbol": new.upper()[:20],
                    "changed_on": changed_on,
                    "company": company[:200] or None,
                }
            )
    return out


def chain(changes: list[tuple[str, str, date]], symbol: str) -> list[tuple[str, date]]:
    """(old symbol, used before this day) for every earlier name of `symbol`, newest first.

    `changes` are (old, new, changed_on). An old symbol only covers the days before its change,
    so a ticker later given to another company is never stitched into this one's history."""
    by_new: dict[str, list[tuple[str, date]]] = {}
    for old, new, when in changes:
        by_new.setdefault(new, []).append((old, when))
    out: list[tuple[str, date]] = []
    seen = {symbol}
    current, before = symbol, date.max
    while True:
        earlier = [(o, w) for o, w in by_new.get(current, []) if w < before and o not in seen]
        if not earlier:
            return out
        old, when = max(earlier, key=lambda x: x[1])  # the most recent rename into `current`
        out.append((old, when))
        seen.add(old)
        current, before = old, when
