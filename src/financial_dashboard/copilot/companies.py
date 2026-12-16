"""Finding the companies a question names: by ticker, by name, or by what people call them."""

import re
import time
from dataclasses import dataclass

from sqlalchemy import select

from financial_dashboard.copilot.base import Company
from financial_dashboard.copilot.text import normalise
from financial_dashboard.db.models import Holding, Instrument
from financial_dashboard.db.session import session
from financial_dashboard.read.events import display_symbol

# what people say, for names the exchange spells differently
NICKNAMES = {
    "sbi": "SBIN",
    "state bank": "SBIN",
    "ril": "RELIANCE",
    "infosys": "INFY",
    "zomato": "ETERNAL",
    "hul": "HINDUNILVR",
    "hindustan unilever": "HINDUNILVR",
    "l&t": "LT",
    "larsen": "LT",
    "airtel": "BHARTIARTL",
    "bharti": "BHARTIARTL",
    "m&m": "M&M",
    "mahindra": "M&M",
    "kotak": "KOTAKBANK",
    "dmart": "DMART",
    "policybazaar": "POLICYBZR",
    "hdfc": "HDFCBANK",
    "icici": "ICICIBANK",
    "axis": "AXISBANK",
    "vi": "IDEA",
    "vodafone": "IDEA",
    "maruti": "MARUTI",
    "bajaj finance": "BAJFINANCE",
    "tata motors": "TMPV",
    "jio financial": "JIOFIN",
    "jio fin": "JIOFIN",
    "bob": "BANKBARODA",
    "sun pharma": "SUNPHARMA",
    "dr reddy": "DRREDDY",
    "dr reddys": "DRREDDY",
    "asian paints": "ASIANPAINT",
    "ultratech": "ULTRACEMCO",
    "lic": "LICI",
    "ola": "OLAELEC",
    "adani enterprises": "ADANIENT",
    "indigo": "INDIGO",
    "hcl": "HCLTECH",
    "hcl tech": "HCLTECH",
    "coal india": "COALINDIA",
    "infibeam": "CCAVENUE",
    "jsw": "JSWSTEEL",
    "jindal steel": "JINDALSTEL",
    "adani ports": "ADANIPORTS",
    "adani green": "ADANIGREEN",
    "adani power": "ADANIPOWER",
    "tata power": "TATAPOWER",
    "tata steel": "TATASTEEL",
}
_TAIL = re.compile(r"\b(?:ltd|limited|the|co|company|corporation|corp|india|inc)\b")
# tickers and first names that are also ordinary words in a question about shares
COMMON = frozenset(
    [
        "a",
        "aaj",
        "active",
        "all",
        "an",
        "and",
        "any",
        "apollo",
        "are",
        "asset",
        "auto",
        "balance",
        "bank",
        "best",
        "bharat",
        "big",
        "can",
        "capital",
        "cash",
        "cement",
        "central",
        "city",
        "coming",
        "credit",
        "day",
        "dollar",
        "east",
        "energy",
        "fact",
        "finance",
        "first",
        "focus",
        "food",
        "fund",
        "funds",
        "future",
        "gas",
        "general",
        "global",
        "gold",
        "good",
        "green",
        "growth",
        "hind",
        "hindustan",
        "hold",
        "home",
        "idea",
        "in",
        "index",
        "india",
        "indian",
        "info",
        "international",
        "is",
        "it",
        "jai",
        "kab",
        "kal",
        "kitna",
        "kya",
        "last",
        "life",
        "list",
        "market",
        "max",
        "me",
        "media",
        "mera",
        "metro",
        "money",
        "moon",
        "more",
        "motors",
        "my",
        "national",
        "new",
        "next",
        "nifty",
        "north",
        "ocean",
        "of",
        "oil",
        "om",
        "on",
        "one",
        "orders",
        "orient",
        "paper",
        "pharma",
        "power",
        "premier",
        "prime",
        "quality",
        "quick",
        "rain",
        "rate",
        "real",
        "result",
        "results",
        "rose",
        "royal",
        "safe",
        "score",
        "sector",
        "sensex",
        "share",
        "shares",
        "shree",
        "signal",
        "silver",
        "sky",
        "smart",
        "south",
        "sri",
        "standard",
        "star",
        "steel",
        "stock",
        "stocks",
        "sugar",
        "sun",
        "super",
        "tech",
        "the",
        "time",
        "to",
        "top",
        "total",
        "trade",
        "union",
        "united",
        "up",
        "value",
        "vision",
        "weather",
        "west",
        "win",
        "world",
    ]
)


def _short(name: str) -> str:
    return re.sub(r"\s+", " ", _TAIL.sub(" ", normalise(name))).strip()


@dataclass
class Matcher:
    """Phrases (as normalised words) -> company. The longest phrase at a place wins."""

    phrases: dict[str, Company]
    longest: int = 5

    @classmethod
    def build(cls, rows: list[tuple[Company, float]]) -> "Matcher":
        """`rows` are (company, size). Where several share a name's first words, the biggest
        has them: "reliance" is Reliance Industries."""
        rows = sorted(rows, key=lambda r: -(r[1] or 0))
        by_symbol = {c.symbol.upper(): c for c, _ in reversed(rows) if c.symbol}
        phrases: dict[str, Company] = {}
        for c, _ in rows:  # tickers and full names first, whatever the size
            sym, short = normalise(c.symbol), _short(c.name)
            if sym and sym not in COMMON:
                phrases.setdefault(sym, c)
            if short and short not in COMMON:
                phrases.setdefault(short, c)
        for c, _ in rows:
            words = _short(c.name).split()
            for n in (3, 2):
                if len(words) > n:
                    phrases.setdefault(" ".join(words[:n]), c)
            if len(words) > 1 and len(words[0]) >= 4 and words[0] not in COMMON:
                phrases.setdefault(words[0], c)
        for nick, sym in NICKNAMES.items():
            if sym in by_symbol:
                phrases[normalise(nick)] = by_symbol[sym]
        return cls(phrases)

    def find(self, norm: str) -> tuple[Company, ...]:
        words, out, i = norm.split(), [], 0
        while i < len(words):
            for n in range(min(self.longest, len(words) - i), 0, -1):
                hit = self.phrases.get(" ".join(words[i : i + n]))
                if hit:
                    if hit not in out:
                        out.append(hit)
                    i += n
                    break
            else:
                i += 1
        return tuple(out)


_cached: tuple[float, Matcher] | None = None
TTL_S = 600


def matcher() -> Matcher:
    global _cached
    if _cached and time.monotonic() - _cached[0] < TTL_S:
        return _cached[1]
    with session() as s:
        held = set(s.scalars(select(Holding.isin)))
        rows = [
            (Company(i.isin, display_symbol(i) or i.isin, i.name, i.isin in held), i.mcap_cr or 0)
            for i in s.scalars(select(Instrument).where(Instrument.isin.like("INE%")))
        ]
    m = Matcher.build(rows)
    _cached = (time.monotonic(), m)
    return m
