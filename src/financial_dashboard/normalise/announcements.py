"""Exchange announcement rows -> canonical records, persisted with revision links.

NSE is the main feed and BSE the complement, and a company listed on both files the same
document with each. A record is dropped when the other exchange's copy is already stored:
same company, same event type (or both unclassified), filed within DUPLICATE_WINDOW. Over
15-22 Sep 2026 the two copies were a median 4 minutes apart and never more than 30.
"""

import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta

from sqlalchemy import select

from financial_dashboard.core.time import in_market_hours, parse_bse_ts, parse_nse_ts
from financial_dashboard.db.models import Announcement, Instrument
from financial_dashboard.db.session import session, upsert
from financial_dashboard.normalise.labels import normalise_label

log = logging.getLogger(__name__)


Classifier = Callable[[dict], str | None]

DUPLICATE_WINDOW = timedelta(minutes=30)


def to_record(row: dict, isin_by_scrip: dict[str, str], classify: Classifier) -> dict:
    filed_at = parse_bse_ts(row["DT_TM"])
    return {
        "source": "BSE",
        "exchange_ann_id": row["NEWSID"],
        "bse_scrip_cd": str(row["SCRIP_CD"]),
        "isin": isin_by_scrip.get(str(row["SCRIP_CD"])),
        "filed_at": filed_at,
        "filed_on": filed_at.date(),
        "in_market_hours": in_market_hours(filed_at),
        "category_raw": row.get("CATEGORYNAME"),
        "subcategory_raw": row.get("SUBCATNAME"),
        "category_norm": normalise_label(row.get("CATEGORYNAME")),
        "subcategory_norm": normalise_label(row.get("SUBCATNAME")),
        "event_type": classify(row),
        "headline": (row.get("HEADLINE") or "").strip() or None,
        "company_name": (row.get("SLONGNAME") or "").strip() or None,
        "attachment": row.get("ATTACHMENTNAME") or None,
        "raw_json": row,
    }


def to_record_nse(
    row: dict,
    scrip_by_isin: dict[str, str | None],
    classify: Classifier,
    isin_by_symbol: dict[str, str] | None = None,
) -> dict:
    """An NSE row as a record, matched to a company by trading symbol first.

    NSE's feed keeps a company's ISIN from before a face-value split: Persistent Systems files
    under INE262H01013 though its shares have been INE262H01021 since. Matching on the ISIN
    alone left 698 of 2,775 filings (23-26 Sep 2026) without a company. The feed's ISIN is used
    only when the symbol is unknown, and an ISIN we do not know is not kept, as with BSE.
    """
    filed_at = parse_nse_ts(row["an_dt"])
    isin = (isin_by_symbol or {}).get(row.get("symbol") or "")
    if isin is None and row.get("sm_isin") in scrip_by_isin:
        isin = row["sm_isin"]
    subject = row.get("desc")
    return {
        "source": "NSE",
        "exchange_ann_id": f"NSE-{row['seq_id']}",
        "bse_scrip_cd": scrip_by_isin.get(isin) if isin else None,
        "isin": isin,
        "filed_at": filed_at,
        "filed_on": filed_at.date(),
        "in_market_hours": in_market_hours(filed_at),
        "category_raw": None,
        "subcategory_raw": subject,
        "category_norm": None,
        "subcategory_norm": normalise_label(subject),
        "event_type": classify(row),
        "headline": " ".join((row.get("attchmntText") or "").split()) or None,
        "company_name": (row.get("sm_name") or "").strip() or None,
        "attachment": row.get("attchmntFile") or None,
        "raw_json": row,
    }


def cross_duplicates(
    records: list[dict], others: list[tuple[str, str | None, datetime]]
) -> set[int]:
    """Positions in `records` whose copy from the other exchange is already stored. Pure.

    `others` = (isin, event_type, filed_at) of the other exchange's stored rows.
    """
    by_isin: dict[str, list[tuple[str | None, datetime]]] = {}
    for isin, event_type, filed_at in others:
        by_isin.setdefault(isin, []).append((event_type, filed_at))
    dup: set[int] = set()
    for k, r in enumerate(records):
        for event_type, filed_at in by_isin.get(r["isin"] or "", []):
            if event_type == r["event_type"] and abs(filed_at - r["filed_at"]) <= DUPLICATE_WINDOW:
                dup.add(k)
                break
    return dup


def persist_day(
    day: date, rows: list[dict], classify: Classifier, source: str = "BSE"
) -> dict[str, int]:
    """Upsert the day's rows; link re-filings (same scrip + subcategory + day) to the first one."""
    with session() as s:
        pairs = s.execute(select(Instrument.bse_scrip_cd, Instrument.isin)).all()
        if source == "NSE":
            scrip_by_isin = {isin: code for code, isin in pairs}  # noqa: C416
            by_symbol = dict(
                s.execute(
                    select(Instrument.nse_symbol, Instrument.isin).where(
                        Instrument.nse_symbol.is_not(None)
                    )
                ).all()
            )
            records = [to_record_nse(r, scrip_by_isin, classify, by_symbol) for r in rows]
        else:
            isin_by_scrip = {code: isin for code, isin in pairs if code}
            records = [to_record(r, isin_by_scrip, classify) for r in rows]
        others = s.execute(
            select(Announcement.isin, Announcement.event_type, Announcement.filed_at).where(
                Announcement.source != source,
                Announcement.filed_on.between(day - timedelta(days=1), day + timedelta(days=1)),
                Announcement.isin.in_({r["isin"] for r in records if r["isin"]} or {"-"}),
            )
        ).all()
        dup = cross_duplicates(records, [tuple(o) for o in others])
        records = [r for k, r in enumerate(records) if k not in dup]
        n = upsert(
            s,
            Announcement,
            records,
            ["exchange_ann_id"],
            update_cols=[
                "isin",
                "category_norm",
                "subcategory_norm",
                "event_type",
                "headline",
                "attachment",
            ],
        )
        s.flush()
        # revision links: the day's earliest filing per (exchange, company, subject) is the original
        anns = list(
            s.scalars(
                select(Announcement)
                .where(Announcement.filed_on == day)
                .order_by(Announcement.filed_at, Announcement.id)
            )
        )
        first: dict[tuple[str, str, str | None], int] = {}
        linked = 0
        for a in anns:
            company = a.bse_scrip_cd or a.isin  # an NSE-only company has no scrip code
            if company is None:
                continue
            key = (a.source, company, a.subcategory_norm)
            if key in first:
                if a.revision_of != first[key]:
                    a.revision_of = first[key]
                    linked += 1
            else:
                first[key] = a.id
    log.info(
        "%s %s: %d upserted, %d already stored from the other exchange, %d revisions linked",
        source,
        day,
        n,
        len(dup),
        linked,
    )
    return {
        "upserted": n,
        "duplicates": len(dup),
        "revisions": linked,
        "passed_stage1": sum(1 for r in records if r["event_type"]),
        "with_isin": sum(1 for r in records if r["isin"]),
    }
