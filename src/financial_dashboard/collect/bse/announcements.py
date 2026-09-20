"""BSE corporate announcements: sweep one day page by page, keep raw JSON, fetch PDFs on request.

Facts this relies on (verified 2026-09-20, see docs/00-research-findings.md):
- unfiltered queries (strCat=-1) work one day at a time only
- 50 rows per page, Table1[0].ROWCNT is the total
- needs a browser User-Agent and Referer; nothing else
- PDFs live under AttachLive/, older ones move to AttachHis/
"""

import json
import logging
from datetime import date
from pathlib import Path

from financial_dashboard.core.http import Client, save_raw
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

API = "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
REFERER = "https://www.bseindia.com/"
PDF_BASES = (
    "https://www.bseindia.com/xml-data/corpfiling/AttachLive/",
    "https://www.bseindia.com/xml-data/corpfiling/AttachHis/",
)
PAGE_SIZE = 50
MAX_PAGES = 120  # results-season days reach ~90 pages


def _raw_path(day: date) -> Path:
    return settings.raw_dir / "bse" / "announcements" / f"{day.isoformat()}.json"


def _params(day: date, page: int) -> dict[str, str]:
    d = day.strftime("%Y%m%d")
    return {
        "pageno": str(page),
        "strCat": "-1",
        "strPrevDate": d,
        "strScrip": "",
        "strSearch": "P",
        "strToDate": d,
        "strType": "C",
        "subcategory": "-1",
    }


def rowcount(day: date, client: Client | None = None) -> int | None:
    """BSE's own count of filings for the day (one request). None if BSE gave no usable answer."""
    own = client is None
    client = client or Client(referer=REFERER)
    try:
        payload = client.get_json(API, params=_params(day, 1))
    finally:
        if own:
            client.close()
    if not isinstance(payload, dict) or "Table1" not in payload:
        return None
    t1 = payload.get("Table1") or [{}]
    return int(t1[0].get("ROWCNT") or 0)


def sweep_day(day: date, client: Client | None = None) -> list[dict]:
    """Fetch every announcement filed on `day`. Deduped on NEWSID. Raw JSON saved to data/raw."""
    return sweep_day_counted(day, client)[0]


def sweep_day_counted(day: date, client: Client | None = None) -> tuple[list[dict], int | None]:
    """As sweep_day, plus BSE's ROWCNT so the caller can record whether the day is complete."""
    own = client is None
    client = client or Client(referer=REFERER)
    rows: list[dict] = []
    seen: set[str] = set()
    expected: int | None = None
    try:
        for page in range(1, MAX_PAGES + 1):
            payload = client.get_json(API, params=_params(day, page))
            if not isinstance(payload, dict):  # "{}" or "No Record Found!" style responses
                break
            table = payload.get("Table") or []
            if expected is None:
                t1 = payload.get("Table1") or [{}]
                expected = int(t1[0].get("ROWCNT") or 0)
            if not table:
                break
            for r in table:
                nid = r.get("NEWSID")
                if not nid or nid in seen:  # the "Date range exceeded" fake row has no NEWSID
                    continue
                seen.add(nid)
                rows.append(r)
            if len(table) < PAGE_SIZE:
                break
    finally:
        if own:
            client.close()
    if expected is not None and len(rows) != expected:
        log.warning("%s: got %d rows, BSE says %d", day, len(rows), expected)
    save_raw(_raw_path(day), rows)
    log.info("%s: %d announcements", day, len(rows))
    return rows, expected


def load_day(day: date) -> list[dict]:
    """Rows for the day from disk, sweeping if absent."""
    path = _raw_path(day)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return sweep_day(day)


def pdf_path(newsid: str, day: date) -> Path:
    return settings.pdf_dir / f"{day:%Y}" / f"{day:%m}" / f"{newsid}.pdf"


def fetch_pdf(attachment: str, newsid: str, day: date, client: Client | None = None) -> Path | None:
    """Download one filing PDF, trying the live path then the archive path. Idempotent."""
    target = pdf_path(newsid, day)
    if target.exists() and target.stat().st_size > 0:
        return target
    own = client is None
    client = client or Client(referer=REFERER)
    try:
        for base in PDF_BASES:
            resp = client.get(base + attachment)
            ctype = resp.headers.get("content-type", "")
            if resp.status_code == 200 and "pdf" in ctype:
                save_raw(target, resp.content)
                return target
        log.warning("pdf not found: %s", attachment)
        return None
    finally:
        if own:
            client.close()
