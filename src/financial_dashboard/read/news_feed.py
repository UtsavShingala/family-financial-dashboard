"""The News page: headlines about policy, the economy, the world, commodities and markets.

Plain rules, no model: a headline's topic comes from its words, with the feed's own topic as the
fallback; the same story from several outlets is merged into one item; and a story is "big" when
several outlets carry it, when it names something that moves Indian markets (the RBI's rates, the
Fed, crude, a war, the budget), or when it comes from the RBI or SEBI themselves.
"""

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from financial_dashboard.collect.news.rss import is_noise, sources
from financial_dashboard.db.models import Holding, Instrument, NewsItem
from financial_dashboard.db.session import session

TOPICS = ("Policy", "Economy", "World", "Commodities", "Markets")

_TOPIC_WORDS: dict[str, re.Pattern[str]] = {
    "Policy": re.compile(
        r"\b(rbi|repo|monetary policy|mpc|sebi|budget|gst|income tax|tax|cabinet|ministry|minister|"
        r"government|govt|centre|parliament|lok sabha|rajya sabha|bill|regulat\w*|circular|"
        r"policy|scheme|subsid\w*|election|pli|niti aayog|ban|curbs?)\b",
        re.I,
    ),
    "Economy": re.compile(
        r"\b(gdp|inflation|cpi|wpi|iip|pmi|core sector|growth|econom\w*|trade deficit|exports?|"
        r"imports?|forex|reserves|rupee|fiscal deficit|current account|jobs|unemployment|"
        r"consumption|capex|credit growth|monsoon|fta)\b",
        re.I,
    ),
    "World": re.compile(
        r"\b(us|u\.s\.|usa|america\w*|fed|federal reserve|china|chinese|russia\w*|ukrain\w*|"
        r"israel\w*|iran\w*|gaza|middle east|pakistan\w*|trump|biden|europe\w*|ecb|uk|britain|"
        r"japan\w*|war|missile|sanction\w*|tariffs?|g20|g7|imf|world bank|global|geopolitic\w*)\b",
        re.I,
    ),
    "Commodities": re.compile(
        r"\b(crude|brent|oil prices?|opec|natural gas|gold|silver|copper|aluminium|steel prices|"
        r"commodit\w*|coal prices)\b",
        re.I,
    ),
    "Markets": re.compile(
        r"\b(sensex|nifty|stocks?|shares?|ipo|fii|fpi|dii|mutual funds?|sip|market cap|rally|"
        r"sell-?off|bse|nse|equit\w*|bond yields?|q[1-4] results?)\b",
        re.I,
    ),
}

# words that make a story matter to Indian markets; each hit adds weight
_MOVERS = re.compile(
    r"\b(rbi|repo|rate cut|rate hike|monetary policy|inflation|gdp|budget|gst|fed|federal reserve|"
    r"tariffs?|war|attack|sanction\w*|crude|opec|rupee|fii|fpi|sebi|monsoon|election|recession|"
    r"default|downgrade|ban)\b",
    re.I,
)
_STOP = {
    "a",
    "an",
    "the",
    "of",
    "to",
    "in",
    "on",
    "for",
    "and",
    "or",
    "with",
    "at",
    "by",
    "from",
    "as",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "has",
    "have",
    "had",
    "its",
    "it",
    "this",
    "that",
    "these",
    "those",
    "after",
    "over",
    "into",
    "amid",
    "says",
    "said",
    "say",
    "will",
    "may",
    "can",
    "could",
    "new",
    "india",
    "india's",
    "indian",
    "govt",
    "government",
    "year",
    "years",
    "day",
    "week",
    "month",
}

MY_COMPANIES = "Your companies"


@dataclass
class Story:
    title: str
    url: str
    source: str
    summary: str
    published_at: datetime
    topic: str
    official: bool = False
    matched_isin: str | None = None
    also: list[dict] = field(default_factory=list)  # the same story from other outlets

    @property
    def outlets(self) -> int:
        return 1 + len({a["source"] for a in self.also if a["source"] != self.source})


def topic_of(title: str, summary: str, feed_topic: str, official: bool = False) -> str:
    """The topic a headline is about. Official feeds keep theirs; otherwise the words decide."""
    if official:
        return feed_topic
    text = f"{title} {title} {summary}"  # the headline counts double
    scores = {t: len(p.findall(text)) for t, p in _TOPIC_WORDS.items()}
    best = max(scores.values())
    if best == 0:
        return feed_topic
    tops = [t for t, n in scores.items() if n == best]
    return feed_topic if feed_topic in tops else tops[0]


def words(title: str) -> set[str]:
    """Content words cut to five letters, so 'study'/'studying' and 'Russia'/'Russian' match."""
    return {w[:5] for w in re.findall(r"[a-z0-9]+", title.lower()) if len(w) > 2 and w not in _STOP}


# A World headline is shown only if it touches the market. Without this the general feeds bring
# US local news (a shooting in Austin, a Texas ranch) that has nothing to do with Indian stocks.
_MARKET_RELEVANT = re.compile(
    r"\b(econom\w*|market\w*|stocks?|trade|tariffs?|sanction\w*|oil|crude|gas|gold|fed|ecb|"
    r"rates?|inflation|dollar|rupee|yields?|bonds?|recession|gdp|exports?|imports?|war|"
    r"missile|attack\w*|conflict|china|opec|imf|investors?|banks?|chips?|semiconductor\w*|"
    r"supply chain|shipping|currency|debt|budget)\b",
    re.I,
)


def worth_showing(s: "Story") -> bool:
    # the headline alone decides: summaries of unrelated stories often mention "gas" or "market"
    return s.topic != "World" or s.official or bool(_MARKET_RELEVANT.search(s.title))


def same_story(a: str, b: str, threshold: float = 0.4) -> bool:
    wa, wb = words(a), words(b)
    if len(wa) < 3 or len(wb) < 3:
        return False
    return len(wa & wb) / len(wa | wb) >= threshold


def merge(stories: list[Story]) -> list[Story]:
    """One item per story: the earliest-seen item leads, later ones become its 'also' list."""
    out: list[Story] = []
    for s in sorted(stories, key=lambda x: x.published_at):
        lead = next((o for o in out if same_story(o.title, s.title)), None)
        if lead is None:
            out.append(s)
        else:
            lead.also.append({"source": s.source, "url": s.url, "title": s.title})
            lead.official = lead.official or s.official
    return sorted(out, key=lambda x: x.published_at, reverse=True)


def weight(s: Story) -> float:
    """How much a story is likely to matter to the market. Only used to pick the top few."""
    movers = min(3, len(_MOVERS.findall(s.title)))
    return 2.0 * (s.outlets - 1) + movers + (2.0 if s.official else 0.0)


def feed(hours: int = 48, topic: str | None = None, limit: int = 80) -> dict:
    cfg = {x["name"]: x for x in sources()}
    since = datetime.now(UTC) - timedelta(hours=hours)
    with session() as s:
        rows = s.scalars(
            select(NewsItem)
            .where(NewsItem.published_at >= since)
            .order_by(NewsItem.published_at.desc())
        ).all()
        held = set(s.scalars(select(Holding.isin).distinct()))
        names = dict(
            s.execute(
                select(Instrument.isin, Instrument.nse_symbol).where(
                    Instrument.isin.in_({r.matched_isin for r in rows if r.matched_isin} or {"-"})
                )
            ).all()
        )

    stories = []
    for r in rows:
        src = cfg.get(r.source, {})
        if is_noise(r.title, src.get("drop")):
            continue  # also hides rows collected before a filter existed
        official = bool(src.get("official"))
        stories.append(
            Story(
                title=r.title,
                url=r.url,
                source=r.source,
                summary=r.summary or "",
                published_at=r.published_at,
                topic=topic_of(r.title, r.summary or "", src.get("topic", "Markets"), official),
                official=official,
                matched_isin=r.matched_isin,
            )
        )
    merged = merge([x for x in stories if worth_showing(x)])
    counts = {t: sum(1 for x in merged if x.topic == t) for t in TOPICS}
    counts[MY_COMPANIES] = sum(1 for x in merged if x.matched_isin in held)
    if topic == MY_COMPANIES:
        merged = [x for x in merged if x.matched_isin in held]
    elif topic:
        merged = [x for x in merged if x.topic == topic]

    day_ago = datetime.now(UTC) - timedelta(hours=24)
    top = sorted((x for x in merged if x.published_at >= day_ago), key=weight, reverse=True)[:5]

    def as_dict(x: Story) -> dict:
        return {
            "title": x.title,
            "url": x.url,
            "source": x.source,
            "summary": x.summary[:280],
            "published_at": x.published_at.isoformat(),
            "topic": x.topic,
            "official": x.official,
            "outlets": x.outlets,
            "also": x.also[:4],
            "symbol": names.get(x.matched_isin) if x.matched_isin else None,
            "yours": x.matched_isin in held,
        }

    return {
        "hours": hours,
        "topic": topic,
        "topics": [*TOPICS, MY_COMPANIES],
        "counts": counts,
        "top": [as_dict(x) for x in top],
        "latest": [as_dict(x) for x in merged[:limit]],
    }
