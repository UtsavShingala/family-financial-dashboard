"""BSE announcement rows -> canonical announcement records, persisted with revision links."""

import logging
from collections.abc import Callable
from datetime import date

from sqlalchemy import select

from financial_dashboard.core.time import in_market_hours, parse_bse_ts
from financial_dashboard.db.models import Announcement, Instrument
from financial_dashboard.db.session import session, upsert
from financial_dashboard.normalise.labels import normalise_label

log = logging.getLogger(__name__)


Classifier = Callable[[dict], str | None]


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


def persist_day(day: date, rows: list[dict], classify: Classifier) -> dict[str, int]:
    """Upsert the day's rows; link re-filings (same scrip + subcategory + day) to the first one."""
    with session() as s:
        pairs = s.execute(
            select(Instrument.bse_scrip_cd, Instrument.isin).where(
                Instrument.bse_scrip_cd.is_not(None)
            )
        ).all()
        isin_by_scrip = {code: isin for code, isin in pairs}  # noqa: C416
        records = [to_record(r, isin_by_scrip, classify) for r in rows]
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
        # revision links: earliest filing per (scrip, subcategory) on the day is the original
        anns = list(
            s.scalars(
                select(Announcement)
                .where(Announcement.filed_on == day)
                .order_by(Announcement.filed_at, Announcement.id)
            )
        )
        first: dict[tuple[str | None, str | None], int] = {}
        linked = 0
        for a in anns:
            key = (a.bse_scrip_cd, a.subcategory_norm)
            if key in first:
                if a.revision_of != first[key]:
                    a.revision_of = first[key]
                    linked += 1
            else:
                first[key] = a.id
    log.info("%s: %d announcements upserted, %d revisions linked", day, n, linked)
    return {
        "upserted": n,
        "revisions": linked,
        "passed_stage1": sum(1 for r in records if r["event_type"]),
        "with_isin": sum(1 for r in records if r["isin"]),
    }
