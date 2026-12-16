"""News and exchange filings: searched by words and by meaning, answered with the passages found.

Nothing is written by a model: each line is a filing or a story as recorded, with its date and a
link to the original. When nothing fits, it says so rather than showing the least bad match.
"""

import re
from collections.abc import Iterator
from datetime import timedelta
from itertools import zip_longest

from financial_dashboard.copilot.base import Agent, Line, Link, Question
from financial_dashboard.copilot.say import count, day, names
from financial_dashboard.copilot.text import english
from financial_dashboard.core.time import today_ist
from financial_dashboard.read import events, home, news_feed, passages

SHOWN = 5
RECENT_DAYS = 14
CLOSE = 0.70  # below this the best passage is usually about something else (passages.closeness)
# words that ask for news without saying what about
_GENERIC = re.compile(
    r"\b(?:any|the|latest|recent|new|news|khabar|filings?|filed|announce\w*|updates?|about|on|of|in|"
    r"for|from|my|mera|stocks?|shares?|companies|company|holdings?|portfolio|what|whats|is|are|"
    r"was|were|did|does|do|has|have|happened|happening|happen|hua|kya|hai|ha[iy]n|today|aaj|kal|"
    r"yesterday|this|last|week|month|hafte|mahine|tell|me|show|give|batao|dikhao|bata|to|with|"
    r"and|a|an|there|anything|something|why|when|which|who|it|its|ke|ka|ki|ko|par|pe|mein|me|"
    r"market|india|top|big|biggest|important|main|headlines?|exchange|nse|bse|today|ne|koi|nayi|naya)\b"
)
_FILLER = re.compile(r"\b(?:someone|received|got|most|more|do|not|or|if|now|will|came|come)\b")
_MINE = re.compile(r"\b(?:my|mera|our|holdings?|portfolio|i (?:own|hold))\b")


def search_text(q: Question) -> str:
    """What is searched: the question in English, with the full names of the companies in it.
    Hinglish is translated word by word, which leaves filler ("any navy of order received someone
    company to") that pulls in unrelated stories, so there only the words that say something stay."""
    text = english(q.norm)
    if text != q.norm:
        text = " ".join(_FILLER.sub(" ", _GENERIC.sub(" ", text)).split()) or text
    return " ".join([text, *(c.name for c in q.companies)])


def find(q: Question, isins: list[str] | None, k: int, mode: str = "hybrid") -> list[passages.Hit]:
    """The passages for a question. One that names a company looks through its filings first, then
    everywhere, since a news story does not carry the company's code: places alternate."""
    text = search_text(q)
    everywhere = passages.search(text, k=k, mode=mode) if isins is None or q.companies else []
    if isins is None:
        return everywhere
    own = passages.search(text, isins=isins, k=k, mode=mode)
    out: list[passages.Hit] = []
    for pair in zip_longest(own, everywhere):
        out += [h for h in pair if h and h.id not in {x.id for x in out}]
    return out[:k]


def run(q: Question) -> Iterator[Line | Link]:
    topic = q.norm
    for c in q.companies:
        for word in (*c.name.lower().split(), c.symbol.lower()):
            topic = re.sub(rf"\b{re.escape(word)}\b", " ", topic)
    topic = " ".join(_GENERIC.sub(" ", topic).split())
    if q.companies:
        isins: list[str] | None = [c.isin for c in q.companies]
        whose = names([c.name for c in q.companies])
    elif _MINE.search(q.norm):
        isins, whose = sorted(home.held()[0]), "your stocks"
    else:
        isins, whose = None, None

    if topic:
        yield from _search(q, topic, isins, whose)
    elif isins is not None:
        yield from _latest(isins, whose or "your stocks", bool(q.companies))
    else:
        yield from _top()


def _search(q: Question, topic: str, isins: list[str] | None, whose: str | None):
    hits = find(q, isins, SHOWN)
    of = f" for {whose}" if whose else ""
    if not hits:
        yield Line(f"Nothing on record{of} matches that. Filings go back to January 2026.")
        yield Link("Filings", "/filings")
        return
    near = passages.closeness(search_text(q))
    if near is not None and near < CLOSE:
        yield Line("Nothing on record is a close match. The nearest, for what they are worth:")
        hits = hits[:3]
    else:
        yield Line(f"Closest on record{of}, best match first:")
    for h in hits:
        who = f"**{h.symbol}** " if h.symbol and not isins else ""
        yield Line(f"{day(h.day)} · {who}{h.title}", item=True)
        if h.href:
            yield Link(f"{h.symbol or h.source} {day(h.day, False)}", h.href)
    yield Link("Filings", "/filings")


def _latest(isins: list[str], whose: str, named: bool):
    today = today_ist()
    back = 90 if named else RECENT_DAYS
    rows = events.events(today - timedelta(days=back), today, isins=set(isins))
    if not rows:
        yield Line(f"No business filings from {whose} in the last {back} days.")
        yield Link("Filings", "/filings")
        return
    # the newest first for one company; for the whole portfolio the weightiest
    if named:
        rows.sort(key=lambda e: e["filed_at"], reverse=True)
    yield Line(f"{count(len(rows), 'filing')} from {whose} in the last {back} days. The main ones:")
    for e in rows[:SHOWN]:
        after = ""
        if e["moved"] and e["moved"]["vs_market_pct"] is not None:
            v = e["moved"]["vs_market_pct"]
            after = (
                f" ({'+' if v > 0 else '−' if v < 0 else ''}{abs(v):.1f}% against the market since)"
            )
        yield Line(f"{day(e['filed_on'])} · {e['news']['line']}{after}", item=True)
        if e["pdf_url"]:
            yield Link(f"{e['symbol']} {day(e['filed_on'], False)}", e["pdf_url"])
    yield Link("Filings", "/filings")


def _top():
    f = news_feed.feed()
    stories = f["top"][:SHOWN]
    if not stories:
        yield Line("No market stories in the last two days.")
    else:
        yield Line("The biggest stories of the last two days:")
        for s in stories:
            yield Line(f"{s['title']} ({s['source']})", item=True)
            yield Link(s["source"], s["url"])
    yield Link("News", "/news")


AGENT = Agent(
    intent="news",
    title="News and filings",
    examples=("Any news on my stocks?", "Which companies won railway orders?"),
    words=(
        (r"news|khabar|headlines?|stories", 2.2),
        (r"filings?|filed|announce\w*|disclos\w*|press release|exchange notice|intimation", 1.8),
        (r"orders?|contracts?|letter of award|tender", 1.8),
        (
            r"acqui\w*|merg\w*|takeover|demerger|stake|buy ?back|bonus|split|fund ?rais\w*|qip|rights issue",
            1.6,
        ),
        (r"credit rating|rating|upgrade\w*|downgrade\w*", 1.6),
        (
            r"resign\w*|ceo|cfo|appoint\w*|penalt\w*|sebi|fraud|probe|raid\w*|insolvency|court|default\w*|charges?",
            1.6,
        ),
        (
            r"(?:bulk|block) deals?|promoters? (?:\w+ )?(?:sold|bought|selling|buying|sell|buy|bechna|kharidna)",
            1.6,
        ),
        (
            r"what happened|whats happening|kya hua|why (?:is|did|has|are)|latest (?:on|from|about)",
            1.4,
        ),
        (r"updates?|latest", 0.8),
    ),
    with_company=0.3,
    phrases=(
        "any news on reliance",
        "what happened at paytm",
        "latest filings from my companies",
        "which companies won big orders",
        "did tata motors announce anything",
        "why did the company file a clarification",
        "any acquisition announced this week",
        "credit rating changes this month",
        "has anyone resigned at infosys",
        "what did the company tell the exchange",
        "did the usfda approve the plant",
        "any order from the railways",
        "who got a defence contract",
        "news about adani",
        "has the company replied to the press report",
        "what is the story about the joint venture",
        "layoffs news",
        "price hike announced by maruti",
        "kya khabar hai aaj",
        "mere stocks ki koi khabar",
        "company ne kya bola exchange ko",
        "kisne naya order jeeta",
        "any penalty by sebi on my companies",
        "did promoters sell",
        "bulk deals in this stock",
        "is there any update on the merger",
        "insolvency case updates",
        "plant shutdown news",
        "new factory announced",
        "top headlines today",
        "what did rbi say",
        "government policy news",
        "fund raising plans",
        "who is buying a stake in this company",
        "any fraud reported",
        "court case against the company",
        "did they deny the rumour",
        "product launch announced",
        "ne kya elan kiya",
        "exchange ko kya likha",
        "recent announcements from itc",
    ),
    run=run,
)
