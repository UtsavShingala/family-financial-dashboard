"""BSE scrip master: active and suspended equities with ISIN, group and market cap (₹ crore).

Suspended scrips still file announcements, so they are needed to resolve a filing to an ISIN.
REITs / InvITs are not in any equity master; their filings stay without an instrument (~1%).
"""

import json
import logging
from dataclasses import dataclass
from datetime import date

from financial_dashboard.core.http import Client, save_raw
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

URL = (
    "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w"
    "?Group=&Scripcode=&industry=&segment=Equity&status={status}"
)
REFERER = "https://www.bseindia.com/"
STATUSES = ("Active", "Suspended")
SME_GROUPS = {"M", "MT"}
ILLIQUID_GROUPS = {"T", "XT", "Z", "ZP", "P"}


@dataclass(frozen=True)
class Scrip:
    scrip_cd: str
    symbol: str
    name: str
    isin: str | None
    group: str
    mcap_cr: float | None
    industry: str | None
    status: str = "Active"

    @property
    def is_sme(self) -> bool:
        return self.group in SME_GROUPS

    @property
    def is_illiquid(self) -> bool:
        return self.group in ILLIQUID_GROUPS or self.status != "Active"


def _raw_path(day: date, status: str):
    suffix = "" if status == "Active" else f"_{status.lower()}"
    return settings.raw_dir / "bse" / "scrip_master" / f"{day.isoformat()}{suffix}.json"


def fetch(day: date | None = None, status: str = "Active") -> list[dict]:
    """Download one status list and keep the raw JSON for the day."""
    day = day or date.today()
    with Client(referer=REFERER) as c:
        rows = c.get_json(URL.format(status=status))
    save_raw(_raw_path(day, status), rows)
    log.info("scrip master %s: %d rows", status, len(rows))
    return rows


def _rows(day: date, status: str) -> list[dict]:
    path = _raw_path(day, status)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else fetch(day, status)


def parse(rows: list[dict], status: str) -> dict[str, Scrip]:
    out: dict[str, Scrip] = {}
    for r in rows:
        try:
            mcap = float(r["Mktcap"]) if r.get("Mktcap") not in (None, "", "-") else None
        except ValueError:
            mcap = None
        out[str(r["SCRIP_CD"])] = Scrip(
            scrip_cd=str(r["SCRIP_CD"]),
            symbol=(r.get("scrip_id") or "").strip(),
            name=(r.get("Scrip_Name") or r.get("Issuer_Name") or "").strip(),
            isin=r.get("ISIN_NUMBER") or None,
            group=(r.get("GROUP") or "").strip(),
            mcap_cr=mcap,
            industry=r.get("INDUSTRY") or None,
            status=status,
        )
    return out


def load(day: date | None = None) -> dict[str, Scrip]:
    """scrip_cd -> Scrip for the day (active first, suspended fill the gaps), fetching if absent."""
    day = day or date.today()
    out: dict[str, Scrip] = {}
    for status in reversed(STATUSES):  # suspended first so an active row overwrites it
        out.update(parse(_rows(day, status), status))
    return out
