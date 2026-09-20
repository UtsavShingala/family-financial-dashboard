"""Materiality: the value-to-market-cap ratio, a tier from it, and a 0..1 composite score.

Weights live in config/weights.yaml and every score row records the version it used.
"""

import math
from dataclasses import dataclass
from functools import lru_cache

import yaml

from financial_dashboard.core.settings import settings

# thresholds from the spec (§6.4): value/mcap > 0.15 is significant
TIERS = (
    (1.00, "EXTREME"),
    (0.50, "VERY_HIGH"),
    (0.15, "HIGH"),
    (0.05, "MEDIUM"),
    (0.00, "LOW"),
)


@dataclass(frozen=True)
class Weights:
    version: int
    ratio: float
    event: float
    novelty: float
    floor: float
    cap: float
    novelty_first: float
    novelty_unknown: float
    novelty_repeat: float
    event_weights: dict[str, float]


@dataclass(frozen=True)
class Score:
    order_to_mcap: float | None
    tier: str  # EXTREME … LOW, UNKNOWN when unsized, NOT_MATERIAL when the model ruled it out
    alertable: bool  # mainboard, liquid group, sized ratio >= 15%
    materiality: float = 0.0
    event_weight: float = 0.0
    weights_version: int = 1


@lru_cache
def weights() -> Weights:
    d = yaml.safe_load((settings.config_dir / "weights.yaml").read_text(encoding="utf-8"))
    c, r, n = d["components"], d["ratio_scale"], d["novelty"]
    return Weights(
        version=int(d["version"]),
        ratio=float(c["ratio"]),
        event=float(c["event"]),
        novelty=float(c["novelty"]),
        floor=float(r["floor"]),
        cap=float(r["cap"]),
        novelty_first=float(n["first_time"]),
        novelty_unknown=float(n["unknown"]),
        novelty_repeat=float(n["repeat"]),
        event_weights={k: float(v) for k, v in (d.get("event_weights") or {}).items()},
    )


def ratio_score(ratio: float | None, w: Weights) -> float:
    """Log scale: floor (1% of mcap) -> 0, cap (100%) -> 1."""
    if ratio is None or ratio <= w.floor:
        return 0.0
    return min(1.0, math.log(ratio / w.floor) / math.log(w.cap / w.floor))


def score_event(
    event_type: str,
    value_cr: float | None,
    mcap_cr: float | None,
    is_sme: bool,
    is_illiquid: bool,
    is_repeat_customer: bool | None = None,
    is_material_event: bool | None = None,
) -> Score:
    w = weights()
    ew = w.event_weights.get(event_type, 0.3)
    if is_material_event is False:
        return Score(None, "NOT_MATERIAL", False, 0.0, ew, w.version)
    ratio = value_cr / mcap_cr if value_cr is not None and mcap_cr and mcap_cr > 0 else None
    novelty = (
        w.novelty_unknown
        if is_repeat_customer is None
        else (w.novelty_repeat if is_repeat_customer else w.novelty_first)
    )
    materiality = w.ratio * ratio_score(ratio, w) + w.event * ew + w.novelty * novelty
    if ratio is None:
        return Score(None, "UNKNOWN", False, round(materiality, 4), ew, w.version)
    tier = next(name for floor, name in TIERS if ratio >= floor)
    alertable = not is_sme and not is_illiquid and ratio >= 0.15
    return Score(round(ratio, 4), tier, alertable, round(materiality, 4), ew, w.version)


def score_order(
    value_cr: float | None, mcap_cr: float | None, is_sme: bool, is_illiquid: bool
) -> Score:
    """Kept for Slice-0 callers and tests."""
    return score_event("ORDER_WIN", value_cr, mcap_cr, is_sme, is_illiquid)
