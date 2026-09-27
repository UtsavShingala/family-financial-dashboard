"""Scored filings for the day list, the week list and the stock timeline."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from financial_dashboard.collect.bse.announcements import PDF_BASES
from financial_dashboard.db.models import (
    Announcement,
    AnnouncementExtract,
    AnnouncementScore,
    Instrument,
)
from financial_dashboard.db.session import session
from financial_dashboard.read.news import news_line
from financial_dashboard.score.moved import MoveCalculator, to_ist
from financial_dashboard.score.precedent import lookup as precedent_lookup


def pdf_url(attachment: str | None) -> str | None:
    """Where the filing's own PDF lives. NSE rows store the full address; BSE rows store a file
    name under AttachLive/."""
    if not attachment:
        return None
    return attachment if attachment.startswith("http") else PDF_BASES[0] + attachment


def display_symbol(i: Instrument | None, fallback: str | None = None) -> str | None:
    if i is None:
        return fallback
    return i.nse_symbol or i.bse_symbol or i.bse_scrip_cd or fallback


def event_dict(
    s: Session,
    calc: MoveCalculator,
    a: Announcement,
    e: AnnouncementExtract | None,
    sc: AnnouncementScore | None,
    i: Instrument | None,
) -> dict:
    mv = calc.move(i.nse_symbol if i else None, a.filed_at)
    if mv is not None:
        moved_reason = None
    elif i is None or not i.nse_symbol:
        moved_reason = "no_price_data"  # BSE-only or SME listing: our prices come from NSE
    else:
        moved_reason = "awaiting_session"  # the first session after the filing has not closed yet
    pr = precedent_lookup(s, a.isin, a.event_type, a.filed_at) if a.event_type else None
    ratio = sc.order_to_mcap if sc else None
    news = news_line(
        a.event_type,
        (i.name if i else a.company_name) or "",
        a.subcategory_norm,
        a.headline,
        # an amount goes into the sentence only if it was trusted enough to size the event
        e.value_cr if e and ratio is not None else None,
        ratio,
        counterparty=e.counterparty if e else None,
        summary=e.summary if e else None,
        rating_action=e.rating_action if e else None,
    )
    return {
        "id": a.id,
        "newsid": a.exchange_ann_id,
        "event_type": a.event_type,
        "category": a.category_norm,
        "subcategory": a.subcategory_norm,
        "symbol": display_symbol(i, a.bse_scrip_cd),
        "name": (i.name if i else a.company_name) or "",
        "group": i.bse_group if i else None,
        "is_sme": i.is_sme if i else None,
        "is_illiquid": i.is_illiquid if i else None,
        "mcap_cr": i.mcap_cr if i else None,
        "filed_at": to_ist(a.filed_at).isoformat(),
        "filed_on": a.filed_on.isoformat(),
        "in_market_hours": a.in_market_hours,
        "headline": " ".join((a.headline or "").split()),
        "news": news,
        "pdf_url": pdf_url(a.attachment),
        "exchange": a.source,
        "revision_of": a.revision_of,
        "summary": e.summary if e else None,
        "counterparty": e.counterparty if e else None,
        "rating_action": e.rating_action if e else None,
        "method": e.method if e else None,
        "model": e.model if e else None,
        "evidence_verified": e.evidence_verified if e else None,
        "llm_pending": bool(e.needs_llm) if e else False,
        "order": {
            "value_cr": e.value_cr,
            "amount": e.amount,
            "unit": e.unit,
            "currency": e.currency,
            "evidence": e.evidence,
            "source": e.evidence_source,
        }
        if e and e.amount is not None
        else None,
        "score": {
            "order_to_mcap": sc.order_to_mcap if sc else None,
            "tier": sc.tier if sc else "UNKNOWN",
            "alertable": sc.alertable if sc else False,
            "materiality": (sc.materiality if sc else None) or 0.0,
        },
        "moved": {
            "reaction_day": mv.reaction_day.isoformat(),
            "last_day": mv.last_day.isoformat(),
            "sessions": mv.sessions,
            "stock_pct": mv.stock_pct,
            "market_pct": mv.market_pct,
            "vs_market_pct": mv.vs_market_pct,
        }
        if mv
        else None,
        "moved_reason": moved_reason,
        "precedent": {
            "n": pr.n,
            "median_ret_5d": pr.median_ret_5d,
            "median_vs_market_5d": pr.median_vs_market_5d,
            "gave_back": pr.gave_back,
        }
        if pr and pr.n
        else None,
    }


def _base_query():
    return (
        select(Announcement, AnnouncementExtract, AnnouncementScore, Instrument)
        .outerjoin(AnnouncementExtract, AnnouncementExtract.announcement_id == Announcement.id)
        .outerjoin(AnnouncementScore, AnnouncementScore.announcement_id == Announcement.id)
        .outerjoin(Instrument, Instrument.isin == Announcement.isin)
    )


def events(
    start: date,
    end: date,
    event_type: str | None = None,
    include_revisions: bool = False,
    mainboard_only: bool = False,
    limit: int | None = None,
    isins: set[str] | None = None,
) -> list[dict]:
    """Stage-1 passes filed between `start` and `end` inclusive, most material first.
    `isins` narrows the list to those companies (the family's holdings, on Home)."""
    q = _base_query().where(
        Announcement.filed_on.between(start, end), Announcement.event_type.is_not(None)
    )
    if isins is not None:
        q = q.where(Announcement.isin.in_(isins or {"-"}))
    if event_type:
        q = q.where(Announcement.event_type == event_type)
    if not include_revisions:
        q = q.where(Announcement.revision_of.is_(None))
    if mainboard_only:
        q = q.where(Instrument.is_sme.is_(False), Instrument.is_illiquid.is_(False))
    q = q.order_by(AnnouncementScore.materiality.desc().nulls_last(), Announcement.filed_at.desc())
    if limit:
        q = q.limit(limit)
    with session() as s:
        calc = MoveCalculator(s)
        out = [event_dict(s, calc, a, e, sc, i) for a, e, sc, i in s.execute(q)]
    out.sort(key=lambda x: -x["score"]["materiality"])
    return out


def day_events(
    day: date, event_type: str | None = None, include_revisions: bool = True
) -> list[dict]:
    return events(day, day, event_type=event_type, include_revisions=include_revisions)
