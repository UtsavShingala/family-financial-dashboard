"""The filing pipeline for one day: sweep -> persist -> classify -> extract -> score -> bars.

NSE is the main feed (one request covers two days) and BSE the complement; see
normalise/announcements.py for how the two copies of one filing become one.
"""

import logging
from datetime import UTC, date, datetime, time, timedelta
from time import sleep

from sqlalchemy import func, select

from financial_dashboard.classify.stage1 import classify, classify_nse, event_config
from financial_dashboard.collect.bse import announcements
from financial_dashboard.collect.bse.announcements import REFERER
from financial_dashboard.collect.nse import announcements as nse_announcements
from financial_dashboard.collect.nse.client import NseClient
from financial_dashboard.core.http import Client
from financial_dashboard.core.settings import settings
from financial_dashboard.core.time import today_ist
from financial_dashboard.db.models import (
    Announcement,
    AnnouncementExtract,
    AnnouncementScore,
    Instrument,
)
from financial_dashboard.db.session import session, upsert
from financial_dashboard.extract.service import ExtractResult, extract_event
from financial_dashboard.extract.text import pdf_text
from financial_dashboard.jobs import collect
from financial_dashboard.normalise.announcements import persist_day
from financial_dashboard.score.materiality import score_event, weights

log = logging.getLogger(__name__)

# intraday bars are only worth fetching for events that could plausibly move the stock
BARS_MIN_MATERIALITY = 0.45
# filing PDFs: 40-50 a day on NSE. Spaced out, and given up for the run after a few failures in a
# row, so a refusing exchange never sees a burst (BSE blocked this machine for exactly that)
PDF_PAUSE_S = 2.0
PDF_GIVE_UP_AFTER = 3


def sweep(day: date | None = None) -> dict:
    """The scheduled BSE job: re-sweep the day and process anything new."""
    return process_day(day or today_ist(), refresh=True)


def nse_sweep(days_back: int = 1) -> dict:
    """The scheduled NSE job: yesterday and today in one request, then each day processed.

    Yesterday is included so the morning run picks up filings made late the night before.
    """
    today = today_ist()
    days = nse_announcements.sweep(today - timedelta(days=days_back), today)
    out = {
        d.isoformat(): process_day(d, source="NSE", rows=rows) for d, rows in sorted(days.items())
    }
    return {
        day: {k: v[k] for k in ("filings", "upserted", "duplicates", "passed_stage1", "processed")}
        for day, v in out.items()
    }


def _provider():
    if not settings.llm_enabled:
        return None
    from financial_dashboard.extract.llm.providers.openai_compat import OpenAICompatProvider

    return OpenAICompatProvider()


def llm_calls_today(s) -> int:
    start = datetime.combine(datetime.now(UTC).date(), time.min, tzinfo=UTC)
    return int(
        s.scalar(
            select(func.coalesce(func.sum(AnnouncementExtract.llm_calls), 0)).where(
                AnnouncementExtract.extracted_at >= start
            )
        )
        or 0
    )


def process_day(
    day: date,
    refresh: bool = False,
    reextract: bool = False,
    source: str = "BSE",
    rows: list[dict] | None = None,
    pdfs: bool = True,
    bars: bool = True,
) -> dict:
    """Persist one exchange's rows for the day, then extract and score every new event filing
    of that day, whichever exchange it came from. `rows` skips the fetch when already in hand.

    `pdfs=False` reads headlines only and `bars=False` skips intraday bars. The history fill uses
    both: old order sizes were left unread by choice, and intraday bars only go back 60 days."""
    expected: int | None = None
    if rows is not None:
        pass
    elif source == "NSE":
        rows = (
            nse_announcements.sweep(day, day)[day] if refresh else nse_announcements.load_day(day)
        )
    elif refresh:
        rows, expected = announcements.sweep_day_counted(day)
    else:
        rows = announcements.load_day(day)
    stats = persist_day(day, rows, classify_nse if source == "NSE" else classify, source)
    provider = _provider()
    ew = weights().event_weights

    with session() as s:
        passes = list(
            s.scalars(
                select(Announcement).where(
                    Announcement.filed_on == day, Announcement.event_type.is_not(None)
                )
            )
        )
        existing = {
            e.announcement_id: e
            for e in s.scalars(
                select(AnnouncementExtract).where(
                    AnnouncementExtract.announcement_id.in_([a.id for a in passes] or [0])
                )
            )
        }

        def pending(a: Announcement) -> bool:
            e = existing.get(a.id)
            return e is None or reextract or bool(e.needs_llm and provider is not None)

        # most important event types first, so a tight model budget is spent where it matters
        todo = sorted(
            (a for a in passes if pending(a)), key=lambda a: -ew.get(a.event_type or "", 0.3)
        )
        inst = {
            i.isin: i
            for i in s.scalars(
                select(Instrument).where(
                    Instrument.isin.in_([a.isin for a in todo if a.isin] or ["-"])
                )
            )
        }
        budget = settings.llm_max_calls_per_day - llm_calls_today(s)

        extracts, scores, symbols = [], [], []
        now = datetime.now(UTC)
        pdfs_asked, pdf_failures = 0, 0
        with Client(referer=REFERER) as client, NseClient() as nse:
            for a in todo:
                i = inst.get(a.isin) if a.isin else None
                if event_config(a.event_type).extract:
                    body = ""
                    if pdfs and a.attachment and pdf_failures < PDF_GIVE_UP_AFTER:
                        if pdfs_asked:
                            sleep(PDF_PAUSE_S)
                        pdfs_asked += 1
                        pdf = (
                            nse_announcements.fetch_pdf(a.attachment, nse)
                            if a.source == "NSE"
                            else announcements.fetch_pdf(a.attachment, client)
                        )
                        pdf_failures = 0 if pdf else pdf_failures + 1
                        if pdf_failures == PDF_GIVE_UP_AFTER:
                            log.warning(
                                "%s: %d PDFs failed in a row, reading headlines only",
                                day,
                                pdf_failures,
                            )
                        if pdf:
                            body, a.pdf_scanned = pdf_text(pdf)
                    r = extract_event(
                        a.event_type,
                        (i.name if i else a.company_name) or "",
                        a.headline,
                        body,
                        i.mcap_cr if i else None,
                        provider,
                        budget,
                    )
                    budget -= r.llm_calls
                else:
                    r = ExtractResult(a.event_type, method="none")
                sc = score_event(
                    a.event_type,
                    r.scorable_value_cr,
                    i.mcap_cr if i else None,
                    i.is_sme if i else False,
                    i.is_illiquid if i else False,
                    r.is_repeat_customer,
                    r.is_material_event,
                )
                extracts.append(
                    {
                        "announcement_id": a.id,
                        "event_type": a.event_type,
                        "value_cr": r.value_cr,
                        "amount": r.amount,
                        "unit": r.unit,
                        "currency": r.currency,
                        "evidence": r.evidence,
                        "evidence_source": r.evidence_source,
                        "method": r.method,
                        "model": r.model,
                        "extracted_at": now,
                        "summary": r.summary,
                        "counterparty": r.counterparty,
                        "execution_period_months": r.execution_period_months,
                        "is_repeat_customer": r.is_repeat_customer,
                        "rating_action": r.rating_action,
                        "confidence": r.confidence,
                        "is_material_event": r.is_material_event,
                        "evidence_verified": r.evidence_verified,
                        "needs_llm": r.needs_llm,
                        "llm_calls": r.llm_calls,
                        "prompt_version": r.prompt_version,
                    }
                )
                scores.append(
                    {
                        "announcement_id": a.id,
                        "order_to_mcap": sc.order_to_mcap,
                        "mcap_cr_used": i.mcap_cr if i else None,
                        "tier": sc.tier,
                        "alertable": sc.alertable,
                        "materiality": sc.materiality,
                        "event_weight": sc.event_weight,
                        "weights_version": sc.weights_version,
                        "scored_at": now,
                    }
                )
                if (
                    bars
                    and i
                    and i.nse_symbol
                    and not i.is_sme
                    and a.id not in existing
                    and sc.materiality >= BARS_MIN_MATERIALITY
                ):
                    symbols.append(i.nse_symbol)
        upsert(s, AnnouncementExtract, extracts, ["announcement_id"])
        upsert(s, AnnouncementScore, scores, ["announcement_id"])

    got = collect.collect_bars(symbols) if symbols else {"symbols": 0, "bars": 0}
    out = {
        "day": day.isoformat(),
        "filings": len(rows),
        "upserted": stats["upserted"],
        "duplicates": stats["duplicates"],
        "passed_stage1": stats["passed_stage1"],
        "processed": len(todo),
        "with_value": sum(1 for e in extracts if e["value_cr"] is not None),
        "llm_calls": sum(e["llm_calls"] or 0 for e in extracts),
        "llm_pending": sum(1 for e in extracts if e["needs_llm"]),
        "bars": got["bars"],
        "pdfs": pdfs_asked,
        "bse_rowcnt": expected,
        "complete": expected is None or len(rows) >= expected,
        "with_isin": stats["with_isin"],
    }
    log.info("%s", out)
    return out
