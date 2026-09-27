"""IST clock and market-hours rules."""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)


def now_ist() -> datetime:
    return datetime.now(IST)


def today_ist() -> date:
    return now_ist().date()


def parse_bse_ts(value: str) -> datetime:
    """BSE timestamps look like '2026-09-18T23:57:28.4' (IST, no zone)."""
    return datetime.fromisoformat(value).replace(tzinfo=IST)


def parse_nse_ts(value: str) -> datetime:
    """NSE announcement timestamps look like '25-Sep-2026 23:55:15' (IST, no zone)."""
    return datetime.strptime(value, "%d-%b-%Y %H:%M:%S").replace(tzinfo=IST)


def in_market_hours(ts: datetime) -> bool:
    ts = ts.astimezone(IST)
    return ts.weekday() < 5 and MARKET_OPEN <= ts.time() <= MARKET_CLOSE
