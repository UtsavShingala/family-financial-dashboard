"""NSE corporate events: board meetings, corporate actions, bulk/block deals. Daily JSON pulls."""

import csv
import io
import logging
from datetime import date, datetime, timedelta

from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.core.http import save_raw
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

_D = "%d-%m-%Y"


def _raw(kind: str, day: date):
    return settings.raw_dir / "nse" / kind / f"{day.isoformat()}.json"


def _parse_dmy(value: str | None) -> date | None:
    if not value or value == "-":
        return None
    try:
        return datetime.strptime(value.strip(), "%d-%b-%Y").date()
    except ValueError:
        return None


def fetch_board_meetings(
    day: date, horizon_days: int = 21, client: NseClient | None = None
) -> list[dict]:
    """Meetings intimated for the next `horizon_days`."""
    own = client is None
    client = client or NseClient()
    try:
        payload = client.get_json(
            "board_meetings",
            {
                "index": "equities",
                "from_date": day.strftime(_D),
                "to_date": (day + timedelta(days=horizon_days)).strftime(_D),
            },
        )
    finally:
        if own:
            client.close()
    save_raw(_raw("board_meetings", day), payload)
    return [
        {
            "symbol": r.get("bm_symbol"),
            "isin": r.get("sm_isin"),
            "company": r.get("sm_name"),
            "meeting_date": (_parse_dmy(r.get("bm_date")) or day).isoformat(),
            "purpose": r.get("bm_purpose"),
            "description": r.get("bm_desc"),
            "intimated_at": r.get("bm_timestamp"),
            "attachment": r.get("attachment"),
        }
        for r in payload or []
        if r.get("bm_symbol")
    ]


def parse_corporate_actions(payload: list | None) -> list[dict]:
    """NSE corporate-action rows as stored. Pure."""
    out = []
    for r in payload or []:
        ex = _parse_dmy(r.get("exDate"))
        if not r.get("symbol") or not ex:
            continue
        out.append(
            {
                "symbol": r["symbol"],
                "isin": r.get("isin"),
                "company": r.get("comp"),
                "series": r.get("series"),
                "subject": (r.get("subject") or "").strip(),
                "ex_date": ex.isoformat(),
                "record_date": (_parse_dmy(r.get("recDate")) or ex).isoformat(),
                "face_value": r.get("faceVal"),
            }
        )
    return out


def fetch_corporate_actions_range(start: date, end: date, client: NseClient) -> list[dict]:
    """Every action with an ex-date from `start` to `end`, in one request (a month is a few
    hundred rows at most; no cap was seen)."""
    payload = client.get_json(
        "corporate_actions",
        {"index": "equities", "from_date": start.strftime(_D), "to_date": end.strftime(_D)},
    )
    return parse_corporate_actions(payload)


def fetch_corporate_actions(
    day: date, lookback_days: int = 30, horizon_days: int = 60, client: NseClient | None = None
) -> list[dict]:
    own = client is None
    client = client or NseClient()
    try:
        payload = client.get_json(
            "corporate_actions",
            {
                "index": "equities",
                "from_date": (day - timedelta(days=lookback_days)).strftime(_D),
                "to_date": (day + timedelta(days=horizon_days)).strftime(_D),
            },
        )
    finally:
        if own:
            client.close()
    save_raw(_raw("corporate_actions", day), payload)
    return parse_corporate_actions(payload)


DEAL_TYPES = (("BULK", "bulk_deals"), ("BLOCK", "block_deals"))


def _num(text: str | None) -> float:
    try:
        return float(str(text or 0).replace(",", "").strip() or 0)
    except ValueError:
        return 0.0


def parse_deals_csv(text: str, deal_type: str) -> list[dict]:
    """NSE's bulk/block deal CSV as stored rows. Pure. Columns carry trailing spaces in their
    names and Indian digit grouping in quantities ("7,72,182")."""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        r = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
        sym, day = r.get("Symbol"), _parse_dmy((r.get("Date") or "").title())
        if not sym or not day:
            continue
        out.append(
            {
                "deal_type": deal_type,
                "date": day.isoformat(),
                "symbol": sym,
                "client_name": r.get("Client Name", ""),
                "buy_sell": r.get("Buy / Sell", "").upper()[:4],
                "qty": _num(r.get("Quantity Traded")),
                "price": _num(r.get("Trade Price / Wght. Avg. Price")),
                "remarks": r.get("Remarks", ""),
            }
        )
    return out


def fetch_deals_range(start: date, end: date, client: NseClient) -> list[dict]:
    """Bulk and block deals from `start` to `end`: two CSV requests. The JSON form of this
    route stops at 70 rows (found 23 Nov 2026: a busy day alone has more), the CSV does not."""
    out: list[dict] = []
    for deal_type, opt in DEAL_TYPES:
        text = client.get_csv(
            "bulk_block", {"optionType": opt, "from": start.strftime(_D), "to": end.strftime(_D)}
        )
        out += parse_deals_csv(text, deal_type)
    return out


def fetch_deals(day: date, lookback_days: int = 7, client: NseClient | None = None) -> list[dict]:
    """Bulk and block deals of the last `lookback_days`."""
    own = client is None
    client = client or NseClient()
    try:
        return fetch_deals_range(day - timedelta(days=lookback_days), day, client)
    finally:
        if own:
            client.close()
