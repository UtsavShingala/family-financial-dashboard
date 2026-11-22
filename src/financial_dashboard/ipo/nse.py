"""NSE's IPO lists and issue pages, parsed into plain facts. Pure: JSON in, dicts out.

The list (`ipo-current-issue`, `all-upcoming-issues`) gives dates, price text and subscription;
the issue page (`ipo-detail`) gives the lot, the registrar and the subscription by category, as
title/value pairs written for people ("110 Equity Shares and in multiples thereof").
"""

import re
from datetime import date, datetime

_RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:to|-)\s*(?:Rs\.?\s*)?(\d+(?:\.\d+)?)", re.I)
_ONE = re.compile(r"(\d+(?:\.\d+)?)")
_LOT = re.compile(r"([\d,]+)\s*Equity\s+Shares", re.I)
_PERIOD = re.compile(r"(\d{1,2}-[A-Za-z]{3}-\d{4})\s*to\s*(\d{1,2}-[A-Za-z]{3}-\d{4})")


def _day(text: str | None) -> date | None:
    t = (text or "").strip()[:20]
    for fmt in ("%d-%b-%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(t if fmt != "%d-%b-%Y" else t[:11], fmt).date()
        except ValueError:
            continue
    return None


def price_band(text: str | None) -> tuple[float | None, float | None]:
    """'Rs.129 to Rs.136' -> (129, 136); 'Rs. 50' (fixed price) -> (50, 50)."""
    t = (text or "").replace(",", "")
    m = _RANGE.search(t)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = _ONE.search(t)
    return (float(m.group(1)), float(m.group(1))) if m else (None, None)


def _num(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse_list(rows: list[dict] | dict | None, status: str) -> list[dict]:
    """Issues from a list response; `status` is 'open' or 'upcoming'."""
    if not isinstance(rows, list):
        return []
    out = []
    for r in rows:
        symbol = (r.get("symbol") or "").strip().upper()
        if not symbol:
            continue
        low, high = price_band(r.get("issuePrice"))
        out.append(
            {
                "symbol": symbol[:20],
                "series": ((r.get("series") or "EQ").strip().upper())[:5],
                "company": (r.get("companyName") or symbol).strip()[:200],
                "issue_start": _day(r.get("issueStartDate")),
                "issue_end": _day(r.get("issueEndDate")),
                "price_low": low,
                "price_high": high,
                "issue_shares": _num(r.get("issueSize") or r.get("noOfSharesOffered")),
                "subscribed_times": _num(r.get("noOfTime")),
                "status": status,
            }
        )
    return out


def parse_detail(d: dict | None) -> dict:
    """Lot size, registrar, period and per-category subscription from an issue page."""
    if not isinstance(d, dict):
        return {}
    pairs = {
        (x.get("title") or "").strip().lower(): (x.get("value") or "").strip().strip('"')
        for x in (d.get("issueInfo") or {}).get("dataList") or []
        if isinstance(x, dict)
    }
    out: dict = {}
    m = _LOT.search(pairs.get("bid lot", "") or pairs.get("minimum order quantity", ""))
    if m:
        out["lot_size"] = int(m.group(1).replace(",", ""))
    if pairs.get("name of the registrar"):
        out["registrar"] = pairs["name of the registrar"][:120]
    m = _PERIOD.search(pairs.get("issue period", ""))
    if m:
        out["issue_start"], out["issue_end"] = _day(m.group(1)), _day(m.group(2))
    low, high = price_band(pairs.get("price range"))
    if low:
        out["price_low"], out["price_high"] = low, high
    for b in d.get("bidDetails") or []:
        cat = (b.get("category") or "").lower()
        times = _num(b.get("noOfTime"))
        if cat.startswith("retail individual"):
            out["retail_times"] = times
        elif cat.startswith("qualified institutional"):
            out["qib_times"] = times
        elif cat == "non institutional investors":
            out["nii_times"] = times
        elif cat == "total":
            out["subscribed_times"] = times
    return out
