"""Daily closing prices from BSE, for the companies NSE does not list.

Most of the family's holdings trade on both exchanges, and NSE's file covers them. Five do not:
Ultracab, Sarthak, NSDL, Magna Electro and Bharat Global are BSE-only, so until now they had no
price at all — left out of what the portfolio is worth, out of profit, and out of every rule.

BSE's UDiFF bhavcopy is one CSV per trading day covering every scrip, with the ISIN in it, which
is what lets a row be matched to a company we already know.
"""

import csv
import io
import logging
from datetime import date, datetime

from financial_dashboard.core.http import Client
from financial_dashboard.core.routes import route

log = logging.getLogger(__name__)

REFERER = "https://www.bseindia.com/"

# The file carries one row per scrip; these are the only columns we keep.
NUMBERS = {
    "open": "OpnPric",
    "high": "HghPric",
    "low": "LwPric",
    "close": "ClsPric",
    "last": "LastPric",
    "prev_close": "PrvsClsgPric",
    "volume": "TtlTradgVol",
    "turnover": "TtlTrfVal",
    "trades": "TtlNbOfTxsExctd",
}


def url_for(day: date) -> str:
    return route("bse", "bhavcopy").format(yyyymmdd=day.strftime("%Y%m%d"))


def _number(v: str | None) -> float | None:
    try:
        return float((v or "").replace(",", "").strip())
    except ValueError:
        return None


def file_day(data: bytes) -> date | None:
    """The day the file itself says it is for. BSE serves the previous session on a holiday."""
    for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        try:
            return datetime.strptime(row["TradDt"].strip(), "%Y-%m-%d").date()
        except (KeyError, ValueError):
            return None
    return None


def parse(data: bytes, day: date) -> list[dict]:
    """One row per scrip, as facts. Rows without an ISIN or a close are left out."""
    out = []
    for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        if r.get("FinInstrmTp", "STK").strip() != "STK":
            continue
        isin = (r.get("ISIN") or "").strip()
        code = (r.get("FinInstrmId") or "").strip()
        close = _number(r.get("ClsPric"))
        if not code or not isin or close is None:
            continue
        out.append(
            {
                "scrip_cd": code[:10],
                "date": day,
                "isin": isin[:12],
                "symbol": (r.get("TckrSymb") or "").strip()[:20] or None,
                "series": (r.get("SctySrs") or "").strip()[:3] or None,
                **{k: _number(r.get(col)) for k, col in NUMBERS.items()},
            }
        )
    return out


def fetch(day: date, client: Client | None = None) -> bytes | None:
    """The file for `day`, or None when BSE has not published one for it.

    A file whose own TradDt is a different day is refused: on a holiday BSE serves the previous
    session under the holiday's name, which would otherwise be stored as a real day twice.
    """
    own = client is None
    client = client or Client(referer=REFERER)
    try:
        resp = client.get(url_for(day))
        if resp.status_code != 200 or len(resp.content) < 1000:
            return None
        # BSE answers 200 with its own web page when there is no file for the day
        if b"<!DOCTYPE html" in resp.content[:200]:
            return None
        got = file_day(resp.content)
        if got != day:
            log.info("bse eod %s: file is for %s, skipping", day, got)
            return None
        return resp.content
    finally:
        if own:
            client.close()
