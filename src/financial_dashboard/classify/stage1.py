"""Stage 1: a dictionary lookup on the exchanges' own category strings. Kills most of the volume."""

import re
from dataclasses import dataclass
from functools import lru_cache

import yaml

from financial_dashboard.core.settings import settings
from financial_dashboard.normalise.labels import normalise_label


@dataclass(frozen=True)
class EventConfig:
    event_type: str
    extract: bool  # download the PDF and run value/summary extraction


normalise = normalise_label  # kept under its old name for callers and tests


NseRule = tuple[re.Pattern[str] | None, str]  # (text must match, event_type)


@lru_cache
def _load() -> tuple[dict[tuple[str, str], str], dict[str, EventConfig], dict[str, list[NseRule]]]:
    doc = yaml.safe_load((settings.config_dir / "taxonomy.yaml").read_text(encoding="utf-8")) or {}
    table: dict[tuple[str, str], str] = {}
    configs: dict[str, EventConfig] = {}
    nse: dict[str, list[NseRule]] = {}
    for event_type, spec in (doc.get("events") or {}).items():
        # a bare list of pairs is still accepted: it means extract=True
        pairs = spec if isinstance(spec, list) else spec.get("match") or []
        extract = True if isinstance(spec, list) else bool(spec.get("extract", False))
        configs[event_type] = EventConfig(event_type, extract)
        for cat, sub in pairs:
            table[(normalise(cat), normalise(sub))] = event_type
        for entry in [] if isinstance(spec, list) else spec.get("nse") or []:
            subject, pattern = (entry, None) if isinstance(entry, str) else entry
            rule = (re.compile(pattern) if pattern else None, event_type)
            nse.setdefault(normalise(subject), []).append(rule)
    return table, configs, nse


def classify(row: dict) -> str | None:
    """Return the event_type for a BSE announcement row, or None to drop it."""
    key = (normalise(row.get("CATEGORYNAME")), normalise(row.get("SUBCATNAME")))
    return _load()[0].get(key)


def classify_nse(row: dict) -> str | None:
    """Return the event_type for an NSE announcement row, or None to drop it.

    NSE has one subject per filing (`desc`). Where a subject is too broad - director and CFO
    resignations share one - the rule also needs the filing's one-line text to match.
    """
    text = row.get("attchmntText") or ""
    for pattern, event_type in _load()[2].get(normalise(row.get("desc")), []):
        if pattern is None or pattern.search(text):
            return event_type
    return None


def event_config(event_type: str) -> EventConfig:
    return _load()[1].get(event_type) or EventConfig(event_type, False)


def event_types() -> list[str]:
    return list(_load()[1])
