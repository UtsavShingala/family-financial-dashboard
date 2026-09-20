"""AMFI daily NAV file. Parsed by header name: the column set changed on 2026-08-19."""

import logging
from datetime import date, datetime

from financial_dashboard.core.http import Client, save_raw
from financial_dashboard.core.routes import route
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

REQUIRED = {"Scheme Code", "Scheme Name", "Net Asset Value", "Date"}


def _raw(day: date):
    return settings.raw_dir / "amfi" / f"{day.isoformat()}.txt"


def fetch(day: date | None = None) -> str:
    day = day or date.today()
    with Client() as c:
        resp = c.get(route("amfi", "nav_all"))
        resp.raise_for_status()
        text = resp.text
    save_raw(_raw(day), text.encode("utf-8"))
    return text


def parse(text: str) -> list[dict]:
    """Rows from the semicolon file. Category / AMC section lines have no ';' and are skipped."""
    lines = [ln.strip("\r") for ln in text.splitlines()]
    header_idx = next((i for i, ln in enumerate(lines) if ln.startswith("Scheme Code;")), None)
    if header_idx is None:
        raise ValueError("AMFI file: header line not found")
    cols = [c.strip() for c in lines[header_idx].split(";")]
    missing = REQUIRED - set(cols)
    if missing:
        raise ValueError(f"AMFI file schema changed, missing {missing}")
    idx = {c: i for i, c in enumerate(cols)}
    out = []
    for ln in lines[header_idx + 1 :]:
        if ";" not in ln:
            continue
        parts = [p.strip() for p in ln.split(";")]
        if len(parts) != len(cols):
            continue
        try:
            nav = float(parts[idx["Net Asset Value"]])
            d = datetime.strptime(parts[idx["Date"]], "%d-%b-%Y").date()
        except ValueError:
            continue

        def col(name: str, parts: list[str] = parts) -> str | None:
            v = parts[idx[name]] if name in idx else ""
            return v if v and v != "-" else None

        out.append(
            {
                "scheme_code": parts[idx["Scheme Code"]],
                "scheme_name": parts[idx["Scheme Name"]],
                "isin_growth": col("ISIN Div Payout/ ISIN Growth")
                or col("ISIN Div Payout/ISIN Growth"),
                "isin_reinvest": col("ISIN Div Reinvestment"),
                "plan": col("Plan"),
                "option": col("Option"),
                "nav": nav,
                "date": d.isoformat(),
            }
        )
    return out
