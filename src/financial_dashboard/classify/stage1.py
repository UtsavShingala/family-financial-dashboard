"""Stage 1: a dictionary lookup on BSE's own category strings. ~5 ms, kills most of the volume."""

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


@lru_cache
def _load() -> tuple[dict[tuple[str, str], str], dict[str, EventConfig]]:
    doc = yaml.safe_load((settings.config_dir / "taxonomy.yaml").read_text(encoding="utf-8")) or {}
    table: dict[tuple[str, str], str] = {}
    configs: dict[str, EventConfig] = {}
    for event_type, spec in (doc.get("events") or {}).items():
        # a bare list of pairs is still accepted: it means extract=True
        pairs = spec if isinstance(spec, list) else spec.get("match") or []
        extract = True if isinstance(spec, list) else bool(spec.get("extract", False))
        configs[event_type] = EventConfig(event_type, extract)
        for cat, sub in pairs:
            table[(normalise(cat), normalise(sub))] = event_type
    return table, configs


def classify(row: dict) -> str | None:
    """Return the event_type for a BSE announcement row, or None to drop it."""
    key = (normalise(row.get("CATEGORYNAME")), normalise(row.get("SUBCATNAME")))
    return _load()[0].get(key)


def event_config(event_type: str) -> EventConfig:
    return _load()[1].get(event_type) or EventConfig(event_type, False)


def event_types() -> list[str]:
    return list(_load()[1])
