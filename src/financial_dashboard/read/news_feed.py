"""The News page: headlines about policy, the economy, the world, commodities and markets.

Plain rules, no model: a headline's topic comes from its words, with the feed's own topic as the
fallback; the same story from several outlets is merged into one item; and a story is "big" when
several outlets carry it, when it names something that moves Indian markets (the RBI's rates, the
Fed, crude, a war, the budget), or when it comes from the RBI or SEBI themselves.
"""

import re
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from financial_dashboard.collect.news.rss import is_noise, sources
from financial_dashboard.db.models import Holding, Instrument, NewsItem
from financial_dashboard.db.session import session
from financial_dashboard.read.news_signals import (
    Group,
    Rules,
    Signal,
    rules,
    sectors_in,
    signals_in,
    speculative,
)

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
    r"missile|air ?strikes?|drones?|conflict|invasion|ceasefire|china|opec|imf|investors?|"
    r"banks?|chips?|semiconductor\w*|supply chain|shipping|currency|debt|budget)\b",
    re.I,
)

# Checked before the list above, because one market word is enough to let a story through and
# American domestic news is full of them: welfare cheques mention "debt", a crime story mentioned
# "attacks". None of it moves an Indian stock.
_NOT_RELEVANT = re.compile(
    r"\b(social security|medicare|medicaid|food stamps|snap benefits|irs refund|"
    r"student loans?|dems|democrats?|republicans?|gop|congressman|senator|"
    r"shooting|shot dead|murder|stabb\w*|arrested|teen|lottery|"
    r"horoscope|zodiac|recipe|weight loss|celebrity|royal family)\b",
    re.I,
)


def worth_showing(s: "Story", strict: bool = False) -> bool:
    """World stories, and every story from a `strict` feed (general feeds that mix in features
    and lifestyle), are shown only if the headline itself touches the market. The headline alone
    decides: summaries of unrelated stories often mention "gas" or "market"."""
    if s.official or not (strict or s.topic == "World"):
        return True
    if _NOT_RELEVANT.search(s.title):
        return False
    return bool(_MARKET_RELEVANT.search(s.title))


def same_story(a: str, b: str, threshold: float = 0.4) -> bool:
    wa, wb = words(a), words(b)
    if len(wa) < 3 or len(wb) < 3:
        return False
    return len(wa & wb) / len(wa | wb) >= threshold


def merge(stories: list[Story], threshold: float = 0.4) -> list[Story]:
    """One item per story: the earliest-seen item leads, later ones become its 'also' list.

    The same rule as same_story(), made fast: each headline's words are worked out once, and a
    word index means a headline is compared only with stories sharing a word. Comparing every
    pair, with the words recomputed each time, took 15 s for a week of feeds."""
    out: list[Story] = []
    lead_words: list[set[str]] = []
    index: dict[str, list[int]] = {}
    for s in sorted(stories, key=lambda x: x.published_at):
        ws = words(s.title)
        lead = None
        if len(ws) >= 3:
            candidates = sorted({k for w in ws for k in index.get(w, ())})
            for k in candidates:  # in order of first appearance, as before
                lw = lead_words[k]
                if len(lw) >= 3 and len(ws & lw) / len(ws | lw) >= threshold:
                    lead = out[k]
                    break
        if lead is None:
            out.append(s)
            lead_words.append(ws)
            for w in ws:
                index.setdefault(w, []).append(len(out) - 1)
        else:
            lead.also.append({"source": s.source, "url": s.url, "title": s.title})
            lead.official = lead.official or s.official
    return sorted(out, key=lambda x: x.published_at, reverse=True)


def weight(s: Story) -> float:
    """How much a story is likely to matter to the market. Only used to pick the top few."""
    movers = min(3, len(_MOVERS.findall(s.title)))
    return 2.0 * (s.outlets - 1) + movers + (2.0 if s.official else 0.0)


SIGNAL_HOURS = 36  # signals are about now: only recent headlines raise one


def _group(g: Group, r: Rules, held: dict[str, str | None]) -> dict:
    """A helped or hurt group, with the family's holdings that fall in it."""
    if g.sector:
        mine = sorted(sym for sym, ind in held.items() if ind == g.sector)
    else:
        mine = sorted(sym for sym in held if sym in g.symbols)
    return {
        "label": g.label,
        "symbols": list(g.symbols),
        "sector": r.sectors[g.sector][0] if g.sector in r.sectors else None,
        "held": mine,
    }


def _score(items: list[tuple[Story, Signal]]) -> tuple[int, datetime]:
    return (sum(st.outlets for st, _ in items), max(st.published_at for st, _ in items))


def _signal_cards(
    merged: list[Story], found: dict[int, list[Signal]], r: Rules, held: dict[str, str | None]
) -> list[dict]:
    """One card per rule: the direction most outlets report, and the story that says it best."""
    since = datetime.now(UTC) - timedelta(hours=SIGNAL_HOURS)
    by_rule: dict[str, dict[str, list[tuple[Story, Signal]]]] = {}
    for x in merged:
        if x.published_at < since:
            continue
        for sig in found.get(id(x), []):
            by_rule.setdefault(sig.rule.id, {}).setdefault(sig.direction, []).append((x, sig))
    scored = []
    for sides in by_rule.values():
        direction, items = max(sides.items(), key=lambda kv: _score(kv[1]))
        best, sig = max(items, key=lambda it: (it[0].outlets, it[0].published_at))
        helps = [_group(g, r, held) for g in sig.helps]
        hurts = [_group(g, r, held) for g in sig.hurts]
        card = {
            "id": sig.rule.id,
            "direction": direction,
            "name": sig.name,
            "why": sig.rule.why,
            "helps": helps,
            "hurts": hurts,
            "whole_market": sig.whole_market,
            "held_helped": sorted({h for g in helps for h in g["held"]}),
            "held_hurt": sorted({h for g in hurts for h in g["held"]}),
            "headlines": sum(len(v) for v in sides.values()),
            "mixed": len(sides) > 1,  # some headlines point the other way
            # every headline behind it is a forecast ("could hike", "odds of a hike")
            "possible": all(speculative(st.title) for st, _ in items),
            "story": {
                "title": best.title,
                "url": best.url,
                "source": best.source,
                "published_at": best.published_at.isoformat(),
                "outlets": best.outlets,
            },
        }
        scored.append((_score(items), card))
    scored.sort(key=lambda sc: sc[0], reverse=True)
    return [card for _, card in scored]


_CACHE_S = 120  # feeds refresh every half hour; Home and News both ask on every visit
_cache: dict[tuple, tuple[float, dict]] = {}


def feed(
    hours: int = 48, topic: str | None = None, sector: str | None = None, limit: int = 80
) -> dict:
    key = (hours, topic, sector, limit)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_S:
        return hit[1]
    out = _feed(hours, topic, sector, limit)
    _cache[key] = (time.monotonic(), out)
    return out


def _feed(hours: int, topic: str | None, sector: str | None, limit: int) -> dict:
    cfg = {x["name"]: x for x in sources()}
    r = rules()
    since = datetime.now(UTC) - timedelta(hours=hours)
    with session() as s:
        rows = s.scalars(
            select(NewsItem)
            .where(NewsItem.published_at >= since)
            .order_by(NewsItem.published_at.desc())
        ).all()
        held = dict(
            s.execute(
                select(Instrument.nse_symbol, Instrument.industry)
                .join(Holding, Holding.isin == Instrument.isin)
                .where(Instrument.nse_symbol.is_not(None))
                .distinct()
            ).all()
        )
        held_isins = set(s.scalars(select(Holding.isin).distinct()))
        names = dict(
            s.execute(
                select(Instrument.isin, Instrument.nse_symbol).where(
                    Instrument.isin.in_({x.matched_isin for x in rows if x.matched_isin} or {"-"})
                )
            ).all()
        )

    stories = []
    for row in rows:
        src = cfg.get(row.source, {})
        if is_noise(row.title, src.get("drop")):
            continue  # also hides rows collected before a filter existed
        official = bool(src.get("official"))
        stories.append(
            Story(
                title=row.title,
                url=row.url,
                source=row.source,
                summary=row.summary or "",
                published_at=row.published_at,
                topic=topic_of(row.title, row.summary or "", src.get("topic", "Markets"), official),
                official=official,
                matched_isin=row.matched_isin,
            )
        )
    merged = merge(
        [x for x in stories if worth_showing(x, bool(cfg.get(x.source, {}).get("strict")))]
    )

    # sectors and signals come from every outlet's wording of the story, not only the first
    industries: dict[int, list[str]] = {}
    found: dict[int, list[Signal]] = {}
    whole: dict[int, bool] = {}
    for x in merged:
        titles = [x.title, *(a["title"] for a in x.also)]
        inds: list[str] = []
        sigs: dict[str, Signal] = {}
        for t in titles:
            inds += [i for i in sectors_in(t, r) if i not in inds]
            for sig in signals_in(t, r):
                sigs.setdefault(sig.rule.id, sig)
        industries[id(x)] = inds
        found[id(x)] = list(sigs.values())
        whole[id(x)] = any(r.whole_market.search(t) for t in titles)

    cards = _signal_cards(merged, found, r, held)

    counts = {t: sum(1 for x in merged if x.topic == t) for t in TOPICS}
    counts[MY_COMPANIES] = sum(1 for x in merged if x.matched_isin in held_isins)
    sector_counts: dict[str, int] = {}
    for x in merged:
        for ind in industries[id(x)]:
            sector_counts[ind] = sector_counts.get(ind, 0) + 1

    if topic == MY_COMPANIES:
        merged = [x for x in merged if x.matched_isin in held_isins]
    elif topic:
        merged = [x for x in merged if x.topic == topic]
    if sector:
        merged = [x for x in merged if sector in industries[id(x)]]

    day_ago = datetime.now(UTC) - timedelta(hours=24)
    top = sorted((x for x in merged if x.published_at >= day_ago), key=weight, reverse=True)[:5]

    def as_dict(x: Story) -> dict:
        inds = industries[id(x)]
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
            "yours": x.matched_isin in held_isins,
            "sectors": [r.sectors[i][0] for i in inds],
            "whole_market": whole[id(x)],
            "held_in_sectors": sorted(sym for sym, ind in held.items() if ind in inds),
            "signals": [
                {
                    "id": g.rule.id,
                    "direction": g.direction,
                    "name": g.name,
                    "possible": speculative(x.title),
                }
                for g in found[id(x)]
            ],
        }

    return {
        "hours": hours,
        "topic": topic,
        "sector": sector,
        "topics": [*TOPICS, MY_COMPANIES],
        "counts": counts,
        "sectors": sorted(
            ({"id": i, "label": r.sectors[i][0], "count": n} for i, n in sector_counts.items()),
            key=lambda d: -d["count"],
        ),
        "signals": cards,
        "top": [as_dict(x) for x in top],
        "latest": [as_dict(x) for x in merged[:limit]],
        "sources": [
            {"name": x["name"], "topic": x.get("topic"), "official": bool(x.get("official"))}
            for x in sources()
        ],
    }
