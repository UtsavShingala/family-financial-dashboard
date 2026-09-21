"""Sectors and market signals read from headlines, by the rules in config/news_signals.yaml.

A signal needs its subject and a direction word right next to it ("crude eases", "rupee gains"),
so one headline can carry two ("Rupee gains as crude eases"). An excluded phrase ("edible oil")
blocks only the mention it covers, not the whole headline.
"""

import re
from dataclasses import dataclass, field
from functools import lru_cache

import yaml

from financial_dashboard.core.settings import settings

AFTER = 70  # characters after the subject searched for a direction word
BEFORE = 40  # and before it ("Falling crude prices ...")


@dataclass(frozen=True)
class Group:
    label: str
    symbols: tuple[str, ...] = ()
    sector: str | None = None


@dataclass(frozen=True)
class Rule:
    id: str
    subject: re.Pattern[str]
    up: re.Pattern[str]
    down: re.Pattern[str]
    name_up: str
    name_down: str
    why: str
    helps: tuple[Group, ...] = ()  # when the subject goes up
    hurts: tuple[Group, ...] = ()
    whole_market: str | None = None  # "helps" | "hurts" when it goes up
    not_: re.Pattern[str] | None = None
    require: re.Pattern[str] | None = None


@dataclass(frozen=True)
class Signal:
    rule: Rule
    direction: str  # "up" | "down"

    @property
    def name(self) -> str:
        return self.rule.name_up if self.direction == "up" else self.rule.name_down

    @property
    def helps(self) -> tuple[Group, ...]:
        return self.rule.helps if self.direction == "up" else self.rule.hurts

    @property
    def hurts(self) -> tuple[Group, ...]:
        return self.rule.hurts if self.direction == "up" else self.rule.helps

    @property
    def whole_market(self) -> str | None:
        wm = self.rule.whole_market
        if wm is None or self.direction == "up":
            return wm
        return "hurts" if wm == "helps" else "helps"


@dataclass(frozen=True)
class Rules:
    sectors: dict[str, tuple[str, re.Pattern[str]]]  # NSE industry -> (label, headline words)
    whole_market: re.Pattern[str]
    signals: tuple[Rule, ...] = field(default=())


def _rx(s: str | None) -> re.Pattern[str] | None:
    return re.compile(s, re.I) if s else None


def _groups(items: list[dict] | None) -> tuple[Group, ...]:
    return tuple(
        Group(g["label"], tuple(g.get("symbols") or ()), g.get("sector")) for g in items or ()
    )


def parse_rules(doc: dict) -> Rules:
    signals = []
    for r in doc.get("signals") or []:
        eff = r.get("up_effect") or {}
        signals.append(
            Rule(
                id=r["id"],
                subject=re.compile(r["subject"], re.I),
                up=re.compile(r["up"], re.I),
                down=re.compile(r["down"], re.I),
                name_up=r["name_up"],
                name_down=r["name_down"],
                why=r["why"],
                helps=_groups(eff.get("helps")),
                hurts=_groups(eff.get("hurts")),
                whole_market=eff.get("whole_market"),
                not_=_rx(r.get("not")),
                require=_rx(r.get("require")),
            )
        )
    return Rules(
        sectors={
            ind: (v["label"], re.compile(v["words"], re.I))
            for ind, v in (doc.get("sectors") or {}).items()
        },
        whole_market=re.compile(doc["whole_market"], re.I),
        signals=tuple(signals),
    )


@lru_cache
def rules() -> Rules:
    path = settings.config_dir / "news_signals.yaml"
    return parse_rules(yaml.safe_load(path.read_text(encoding="utf-8")))


def sectors_in(title: str, r: Rules) -> list[str]:
    """NSE industries a headline touches, in config order."""
    return [ind for ind, (_, words) in r.sectors.items() if words.search(title)]


def _nearest(up: re.Pattern[str], down: re.Pattern[str], text: str, last: bool) -> str | None:
    hits = [(m.start(), "up") for m in up.finditer(text)]
    hits += [(m.start(), "down") for m in down.finditer(text)]
    if not hits:
        return None
    hits.sort()
    return hits[-1][1] if last else hits[0][1]


def direction(rule: Rule, title: str) -> str | None:
    if rule.require and not rule.require.search(title):
        return None
    blocked = [m.span() for m in rule.not_.finditer(title)] if rule.not_ else []
    for m in rule.subject.finditer(title):
        if any(a <= m.start() < b for a, b in blocked):
            continue
        d = _nearest(rule.up, rule.down, title[m.end() : m.end() + AFTER], last=False)
        if d is None:
            d = _nearest(
                rule.up, rule.down, title[max(0, m.start() - BEFORE) : m.start()], last=True
            )
        if d:
            return d
    return None


# "RBI could hike rates", "Fed rate hike odds": a forecast, not something that happened
_SPECULATIVE = re.compile(
    r"\b(may|might|could|likely|unlikely|expected|expects?|seen|odds|bets?|chances?|probability|"
    r"forecasts?|predicts?|warns?|fears?|if|poll)\b",
    re.I,
)


def speculative(title: str) -> bool:
    return bool(_SPECULATIVE.search(title))


def signals_in(title: str, r: Rules) -> list[Signal]:
    out = []
    for rule in r.signals:
        d = direction(rule, title)
        if d:
            out.append(Signal(rule, d))
    return out
