"""NSE corporate announcements: a whole date range in one request, raw JSON kept per day.

Facts this relies on (checked 2026-09-27, see docs/00-research-findings.md):
- /api/corporate-announcements?index=equities&from_date=DD-MM-YYYY&to_date=DD-MM-YYYY returns
  every mainboard filing in the range as one list, no paging: 1,083 rows for 25 Sep 2026 in 2 s,
  6,717 rows for 14-26 Sep in 2.4 s
- every row carries sm_isin, a one-line summary (attchmntText) and an absolute PDF URL
- seq_id is unique per filing; an_dt is the filing time in IST
- the feed is not complete: some companies that trade on NSE (Kirloskar Ferrous, Nirlon) have
  no filings in it at all, and BSE's own clarification requests are only on BSE. Over 15-22 Sep
  it held 92% of the event filings BSE had for dual-listed companies, so BSE stays a complement.
"""

import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path

from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.core.http import save_raw
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

TS_FORMAT = "%d-%b-%Y %H:%M:%S"  # an_dt: "25-Sep-2026 23:55:15"


def _raw_path(day: date) -> Path:
    return settings.raw_dir / "nse" / "announcements" / f"{day.isoformat()}.json"


def filed_day(row: dict) -> date:
    return datetime.strptime(row["an_dt"], TS_FORMAT).date()


def by_day(rows: list[dict]) -> dict[date, list[dict]]:
    """Group a range's rows by filing day, dropping repeats of the same seq_id. Pure."""
    out: dict[date, list[dict]] = {}
    seen: set[str] = set()
    for r in rows:
        sid = str(r.get("seq_id") or "")
        if not sid or sid in seen or not r.get("an_dt"):
            continue
        seen.add(sid)
        out.setdefault(filed_day(r), []).append(r)
    return out


def fetch(start: date, end: date, client: NseClient) -> list[dict]:
    """Every mainboard filing from `start` to `end` inclusive, in one request."""
    payload = client.get_json(
        "announcements",
        {
            "index": "equities",
            "from_date": start.strftime("%d-%m-%Y"),
            "to_date": end.strftime("%d-%m-%Y"),
        },
    )
    if not isinstance(payload, list):
        raise ValueError(f"NSE announcements: expected a list, got {type(payload).__name__}")
    return payload


def sweep(start: date, end: date, client: NseClient | None = None) -> dict[date, list[dict]]:
    """Fetch the range, save each day's raw rows, and return them by day.

    A day inside the range with no filings is saved as an empty list, so it reads as swept.
    """
    own = client is None
    client = client or NseClient()
    try:
        days = by_day(fetch(start, end, client))
    finally:
        if own:
            client.close()
    d = start
    while d <= end:
        rows = days.setdefault(d, [])
        save_raw(_raw_path(d), rows)
        d += timedelta(days=1)
    log.info("NSE announcements %s..%s: %d rows", start, end, sum(map(len, days.values())))
    return days


def load_day(day: date) -> list[dict]:
    """Rows for the day from disk, sweeping that single day if absent."""
    path = _raw_path(day)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return sweep(day, day)[day]


def fetch_pdf(url: str, client: NseClient | None = None) -> bytes | None:
    """One filing PDF from nsearchives, in memory only (see the BSE collector for why)."""
    own = client is None
    client = client or NseClient()
    try:
        return client.get_bytes(url)
    except Exception as exc:  # a missing PDF must not stop the day
        log.warning("pdf not fetched: %s (%s)", url, exc)
        return None
    finally:
        if own:
            client.close()
