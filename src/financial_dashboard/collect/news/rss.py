"""RSS news as context. Items are matched to companies by name; never used as a trigger."""

import html
import logging
import re
from datetime import UTC, datetime
from time import mktime

import feedparser
import yaml

from financial_dashboard.core.http import Client, save_raw
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

_STRIP = re.compile(
    r"\b(limited|ltd\.?|india|industries|corporation|corp\.?|company|co\.?|the|&|and)\b|[^\w\s]"
)
_WS = re.compile(r"\s+")
# not news: tips, lists, horoscopes and page furniture that some feeds mix in
NOISE = re.compile(
    r"quote of the day|horoscope|stocks? to buy|stock picks?|buy or sell|top gainers|top losers|"
    r"stocks to watch|share price live|live updates?\b|in pics|photos?:|watch:|video:|podcast|"
    r"webinar|crossword|quiz|^live\b|^in (19|20)\d\d,",
    re.I,
)


def clean_text(raw: str) -> str:
    """Feed summaries carry HTML tags and entities; keep plain words only."""
    return _WS.sub(" ", html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))).strip()


def is_noise(title: str, drop: str | None = None) -> bool:
    return bool(NOISE.search(title) or (drop and re.search(drop, title, re.I)))


def sources() -> list[dict]:
    doc = yaml.safe_load((settings.config_dir / "news_sources.yaml").read_text(encoding="utf-8"))
    return doc.get("sources") or []


def name_key(name: str) -> str:
    """'HMA Agro Industries Ltd' -> 'hma agro'. Used for instrument names and headlines alike."""
    return _WS.sub(" ", _STRIP.sub(" ", name.lower())).strip()


def fetch_all(day: datetime | None = None) -> list[dict]:
    """Fetch every configured feed. A failing feed is logged and skipped."""
    day = day or datetime.now(UTC)
    items: list[dict] = []
    with Client() as c:
        for src in sources():
            try:
                resp = c.get(
                    src["url"],
                    headers={"Accept": "application/rss+xml, application/xml, text/xml, */*"},
                )
                if resp.status_code != 200:
                    log.warning("rss %s -> %s", src["name"], resp.status_code)
                    continue
                parsed = feedparser.parse(resp.content)
            except Exception as exc:
                log.warning("rss %s failed: %s", src["name"], exc)
                continue
            for e in parsed.entries:
                title = clean_text(e.get("title") or "")
                if not title or is_noise(title, src.get("drop")):
                    continue
                ts = None
                for key in ("published_parsed", "updated_parsed"):
                    if getattr(e, key, None):
                        ts = datetime.fromtimestamp(mktime(getattr(e, key)), tz=UTC)
                        break
                items.append(
                    {
                        "source": src["name"],
                        "title": title,
                        "url": e.get("link") or "",
                        "summary": clean_text(e.get("summary") or "")[:500],
                        "published_at": (ts or day).isoformat(),
                    }
                )
    save_raw(settings.raw_dir / "news" / f"{day:%Y-%m-%d}" / f"{day:%H%M%S}.json", items)
    log.info("rss: %d items", len(items))
    return items


def match(items: list[dict], names: dict[str, str], symbols: dict[str, str]) -> list[dict]:
    """Attach matched_isin / matched_by via name keys (>= 2 words or >= 6 chars), then symbols."""
    keys = [(k, isin) for k, isin in names.items() if len(k) >= 6 or " " in k]
    keys.sort(key=lambda kv: -len(kv[0]))  # longest name first
    for it in items:
        title = name_key(it["title"])
        it["matched_isin"], it["matched_by"] = None, None
        for k, isin in keys:
            if f" {k} " in f" {title} ":
                it["matched_isin"], it["matched_by"] = isin, "name"
                break
        if it["matched_isin"] is None:
            for tok in re.findall(r"[A-Z][A-Z0-9&-]{3,}", it["title"]):
                if tok in symbols:
                    it["matched_isin"], it["matched_by"] = symbols[tok], "symbol"
                    break
    return items
