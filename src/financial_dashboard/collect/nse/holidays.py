"""NSE trading holidays. Fetched rarely, read often."""

import json
import logging
from datetime import date, datetime
from functools import cache

import yaml

from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.core.http import save_raw
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)


def _raw_path(year: int):
    return settings.raw_dir / "nse" / "holidays" / f"{year}.json"


def fetch(year: int | None = None) -> list[dict]:
    """Capital-market holidays: [{date, description}]. Saves raw JSON."""
    year = year or date.today().year
    with NseClient() as c:
        payload = c.get_json("holidays", {"type": "trading"})
    save_raw(_raw_path(year), payload)
    return parse(payload)


def parse(payload: dict) -> list[dict]:
    out = []
    for row in payload.get("CM") or []:
        d = datetime.strptime(row["tradingDate"], "%d-%b-%Y").date()
        out.append({"date": d.isoformat(), "description": row.get("description", "")})
    return out


def holidays(year: int | None = None) -> set[date]:
    year = year or date.today().year
    path = _raw_path(year)
    rows = parse(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else fetch(year)
    return {date.fromisoformat(r["date"]) for r in rows}


@cache
def special_sessions() -> frozenset[date]:
    """Weekend days NSE was open (Budget day, Muhurat), from config/special_sessions.yaml."""
    path = settings.config_dir / "special_sessions.yaml"
    if not path.exists():
        return frozenset()
    listed = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out = set()
    for item in listed.get("sessions") or []:
        d = item["date"]
        out.add(d if isinstance(d, date) else date.fromisoformat(str(d)))
    return frozenset(out)


def is_trading_day(d: date) -> bool:
    if d.weekday() >= 5:
        return d in special_sessions()
    return d not in holidays(d.year)
