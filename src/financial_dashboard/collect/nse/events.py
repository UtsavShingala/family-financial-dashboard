"""NSE corporate events: board meetings, corporate actions, bulk/block deals. Daily JSON pulls."""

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


def fetch_deals(day: date, lookback_days: int = 7, client: NseClient | None = None) -> list[dict]:
    """Bulk and block deals. Tries the newer route, then the legacy one."""
    own = client is None
    client = client or NseClient()
    frm, to = (day - timedelta(days=lookback_days)).strftime(_D), day.strftime(_D)
    out: list[dict] = []
    try:
        for deal_type, opt in (("BULK", "bulk_deals"), ("BLOCK", "block_deals")):
            payload = None
            try:
                payload = client.get_json("bulk_block", {"optionType": opt, "from": frm, "to": to})
            except Exception as exc:  # route may have moved again; try legacy for bulk only
                log.warning("bulk_block route failed (%s): %s", opt, exc)
                if deal_type == "BULK":
                    try:
                        payload = client.get_json("bulk_block_legacy", {"from": frm, "to": to})
                    except Exception as exc2:
                        log.warning("legacy bulk route failed: %s", exc2)
            if payload is None:
                continue
            save_raw(_raw(f"deals_{opt}", day), payload)
            rows = payload.get("data") if isinstance(payload, dict) else payload
            for r in rows or []:
                sym = r.get("BD_SYMBOL") or r.get("symbol")
                if not sym:
                    continue
                out.append(
                    {
                        "deal_type": deal_type,
                        "date": (
                            _parse_dmy(r.get("BD_DT_DATE") or r.get("date")) or day
                        ).isoformat(),
                        "symbol": sym,
                        "client_name": (
                            r.get("BD_CLIENT_NAME") or r.get("clientName") or ""
                        ).strip(),
                        "buy_sell": (r.get("BD_BUY_SELL") or r.get("buySell") or "")
                        .strip()
                        .upper()[:4],
                        "qty": float(
                            str(r.get("BD_QTY_TRD") or r.get("quantity") or 0).replace(",", "") or 0
                        ),
                        "price": float(
                            str(r.get("BD_TP_WATP") or r.get("price") or 0).replace(",", "") or 0
                        ),
                        "remarks": r.get("BD_REMARKS") or "",
                    }
                )
    finally:
        if own:
            client.close()
    return out
