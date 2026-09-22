"""Instrument master: BSE scrip master (code, group, mcap) + NSE bhavcopy symbol, joined on ISIN."""

import logging
from datetime import date

from sqlalchemy import select

from financial_dashboard.collect.bse import scrip_master
from financial_dashboard.collect.nse import eod
from financial_dashboard.db.models import Instrument
from financial_dashboard.db.session import session, upsert

log = logging.getLogger(__name__)


def build_rows(
    scrips: dict[str, scrip_master.Scrip], nse_map: dict[str, str], day: date
) -> tuple[list[dict], int]:
    """Pure: instrument rows keyed by ISIN, and the count of BSE scrips skipped for lacking one.

    An ISIN listed twice on BSE keeps its Active row; NSE-only ISINs get a minimal row.
    """
    by_isin: dict[str, dict] = {}
    skipped = 0
    # active first so that a suspended duplicate of the same ISIN never replaces it
    for sc in sorted(scrips.values(), key=lambda s: s.status != "Active"):
        if not sc.isin:
            skipped += 1
            continue
        # DVR share classes (ISIN prefix IN9) carry only the DVR float as "market cap". A filing
        # sized against that is meaningless; the same filing also arrives under the ordinary
        # share, which is sized correctly. So DVR lines stay unsized and are never alertable.
        is_dvr = sc.isin.startswith("IN9")
        by_isin.setdefault(
            sc.isin,
            {
                "isin": sc.isin,
                "name": sc.name[:200],
                "bse_scrip_cd": sc.scrip_cd,
                "bse_symbol": sc.symbol[:20] or None,
                "bse_status": sc.status,
                "nse_symbol": nse_map.get(sc.isin),
                "bse_group": sc.group or None,
                "is_sme": sc.is_sme,
                "is_illiquid": sc.is_illiquid or is_dvr,
                # no "industry": BSE sends that column empty, and writing it here would wipe the
                # industries that collect_industries fills from NSE
                "mcap_cr": None if is_dvr else sc.mcap_cr,
                "mcap_as_of": day,
            },
        )
    for isin, sym in nse_map.items():
        by_isin.setdefault(
            isin,
            {"isin": isin, "name": sym, "nse_symbol": sym, "is_sme": False, "is_illiquid": False},
        )
    return list(by_isin.values()), skipped


def release_moved_codes(s, rows: list[dict]) -> list[tuple[str, str, str]]:
    """Take a BSE code or an NSE symbol off the old ISIN when it has moved to a new one.

    A company's ISIN changes when it splits its face value or restructures: TAAL Tech became
    INE524T01029 on 22 September 2026 while scrip 539956 and the symbol TAALTECH stayed the
    same. Both columns are unique, so the new row cannot be written until the old one lets go.
    The old row is kept, because prices and filings already stored point at that ISIN; it simply
    stops claiming a code that now belongs to another ISIN.
    """
    moved: list[tuple[str, str, str]] = []
    for column, key in (
        (Instrument.bse_scrip_cd, "bse_scrip_cd"),
        (Instrument.nse_symbol, "nse_symbol"),
    ):
        wanted = {r[key]: r["isin"] for r in rows if r.get(key)}
        if not wanted:
            continue
        for old in s.scalars(select(Instrument).where(column.in_(wanted))).all():
            code = getattr(old, key)
            if wanted[code] != old.isin:
                setattr(old, key, None)
                moved.append((key, code, old.isin))
                log.warning("instruments: %s %s moved off %s", key, code, old.isin)
    if moved:
        s.flush()
    return moved


def refresh(day: date, nse_day: date | None = None) -> dict[str, int]:
    """Upsert every ISIN we know. `nse_day` is the last trading day with a bhavcopy on disk."""
    scrips = scrip_master.load(day)
    nse_map: dict[str, str] = {}
    if nse_day:
        raw = eod.fetch_bhavcopy(nse_day)
        if raw:
            nse_map = {isin: sym for sym, isin in eod.parse_bhavcopy_isins(raw).items()}
    rows, skipped = build_rows(scrips, nse_map, day)
    with session() as s:
        moved = release_moved_codes(s, rows)
        n = upsert(s, Instrument, rows, ["isin"])
    log.info("instruments: %d upserted, %d BSE rows without ISIN skipped", n, skipped)
    return {
        "upserted": n,
        "skipped": skipped,
        "nse_symbols": len(nse_map),
        "moved_codes": len(moved),
    }
