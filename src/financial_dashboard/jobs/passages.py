"""Builds the co-pilot's search index: one passage per kept filing and per news story.

Only new rows are written, then vectors are added where they are missing, newest first, in small
batches: a run can be stopped at any point and the next one carries on. No request leaves this
machine (except, the very first time, the model file itself).
"""

import logging
import time
from html import unescape

from sqlalchemy import cast, exists, func, select, update
from sqlalchemy.types import String

from financial_dashboard.core import embed
from financial_dashboard.core.time import IST
from financial_dashboard.db.models import (
    Announcement,
    AnnouncementExtract,
    Instrument,
    NewsItem,
    Passage,
)
from financial_dashboard.db.session import session, upsert
from financial_dashboard.read.events import display_symbol, pdf_url
from financial_dashboard.read.news import news_line

log = logging.getLogger(__name__)

BATCH = 256
PAUSE_S = 0.2  # between batches, so a long first run does not pin the laptop


def title(news: dict) -> str:
    """The plain line, then the exchange's own words when they add something."""
    line, detail = news["line"].replace(" No value was found in the filing.", ""), news["detail"]
    if detail and detail[:40].lower() not in line.lower():
        line = f"{line} {detail}"
    return line if len(line) <= 400 else line[:400].rsplit(" ", 1)[0] + " …"


def filing_passage(a, e, i) -> dict:
    """A filing in a few sentences: the plain line, the exchange's words, the facts read from it."""
    name = (i.name if i else a.company_name) or ""
    head = unescape(" ".join((a.headline or "").split()))
    news = news_line(
        a.event_type,
        name,
        a.subcategory_norm,
        head,
        None,
        None,
        counterparty=e.counterparty if e else None,
        summary=e.summary if e else None,
        rating_action=e.rating_action if e else None,
    )
    symbol = display_symbol(i, a.bse_scrip_cd)
    facts = []
    if e and e.value_cr:
        facts.append(f"Value Rs {e.value_cr:g} crore.")
    if e and e.counterparty:
        facts.append(f"With {e.counterparty}.")
    if e and e.evidence:
        facts.append(" ".join(e.evidence.split())[:300])
    body = " ".join(x for x in (name, symbol or "", news["line"], head, *facts) if x)
    return {
        "kind": "filing",
        "ref": str(a.id),
        "isin": a.isin,
        "symbol": (symbol or "")[:20] or None,
        "day": a.filed_on,
        "title": title(news),
        "body": body[:2000],
        "href": (pdf_url(a.attachment) or "")[:700] or None,
        "source": f"{a.source} filing",
        "vector": None,
    }


def news_passage(n) -> dict:
    title = unescape(" ".join(n.title.split()))
    summary = unescape(" ".join((n.summary or "").split()))
    return {
        "kind": "news",
        "ref": n.url[:700],
        "isin": n.matched_isin,
        "symbol": None,
        "day": n.published_at.astimezone(IST).date(),
        "title": title[:600],
        "body": f"{title}. {summary}"[:2000],
        "href": n.url[:700],
        "source": n.source[:60],
        "vector": None,
    }


def _known(kind: str, ref):
    return exists().where(Passage.kind == kind, Passage.ref == ref)


def add_new() -> dict:
    """Write passages for filings and stories that have none yet."""
    added = {"filings": 0, "news": 0}
    with session() as s:
        q = (
            select(Announcement, AnnouncementExtract, Instrument)
            .outerjoin(AnnouncementExtract, AnnouncementExtract.announcement_id == Announcement.id)
            .outerjoin(Instrument, Instrument.isin == Announcement.isin)
            .where(
                Announcement.event_type.is_not(None),
                Announcement.revision_of.is_(None),
                ~_known("filing", cast(Announcement.id, String)),
            )
        )
        rows = [filing_passage(a, e, i) for a, e, i in s.execute(q)]
        added["filings"] = upsert(s, Passage, rows, ["kind", "ref"], update_cols=[])
        stories = s.scalars(
            select(NewsItem).where(~_known("news", func.substr(NewsItem.url, 1, 700)))
        )
        rows = [news_passage(n) for n in stories if n.title and n.published_at]
        added["news"] = upsert(s, Passage, rows, ["kind", "ref"], update_cols=[])
    return added


def refresh_titles() -> int:
    """Rewrite what a reader sees, after the wording changes. What is searched stays as it was."""
    with session() as s:
        q = (
            select(Passage.id, Passage.title, Announcement, AnnouncementExtract, Instrument)
            .join(Announcement, cast(Announcement.id, String) == Passage.ref)
            .outerjoin(AnnouncementExtract, AnnouncementExtract.announcement_id == Announcement.id)
            .outerjoin(Instrument, Instrument.isin == Announcement.isin)
            .where(Passage.kind == "filing")
        )
        new = [(i, old, filing_passage(a, e, n)["title"]) for i, old, a, e, n in s.execute(q)]
        rows = [{"id": i, "title": title_} for i, old, title_ in new if title_ != old]
        if rows:
            s.execute(update(Passage), rows)
    return len(rows)


def add_vectors(limit: int | None = None, pause_s: float = PAUSE_S) -> int:
    done = 0
    while limit is None or done < limit:
        with session() as s:
            rows = s.execute(
                select(Passage.id, Passage.body)
                .where(Passage.vector.is_(None))
                .order_by(Passage.day.desc(), Passage.id.desc())
                .limit(BATCH)
            ).all()
            if not rows:
                break
            vectors = embed.passages([r.body for r in rows])
            if vectors is None:
                log.warning("no embedding model: the index has words only")
                break
            s.execute(
                update(Passage),
                [{"id": r.id, "vector": v.tobytes()} for r, v in zip(rows, vectors, strict=True)],
            )
        done += len(rows)
        if done % (BATCH * 20) == 0:
            log.info("passages: %d vectors written", done)
        time.sleep(pause_s)
    return done


def build(limit: int | None = None) -> dict:
    added = add_new()
    return {**added, "vectors": add_vectors(limit)}
