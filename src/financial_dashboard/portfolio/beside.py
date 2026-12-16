"""How something else moved on the days the holdings moved: here, gold. Pure.

Facts about the same past days for both, nothing about tomorrow. Weekly moves are used for the
correlation, because a thinly traded holding reacts a day late and would look less related to
everything than it is.
"""

from dataclasses import dataclass

import numpy as np

from financial_dashboard.portfolio.risk import annual_vol_pct, drawdown

WEEK = 5
WORST_SHARE = 0.05


def compound(r: np.ndarray, k: int = WEEK) -> np.ndarray:
    """Returns over whole blocks of `k` sessions; the incomplete first block is dropped."""
    r = r[r.size % k :]
    return (1 + r).reshape(-1, k).prod(axis=1) - 1


def weekly_correlation(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.corrcoef(compound(a), compound(b))[0, 1])


@dataclass(frozen=True)
class BadDays:
    days: int
    mine_pct: float  # average move on those days
    other_pct: float
    other_up: float  # share of those days it rose


def on_bad_days(mine: np.ndarray, other: np.ndarray, share: float = WORST_SHARE) -> BadDays:
    """The worst `share` of days for `mine`, and what `other` did on the same ones."""
    n = max(1, int(mine.size * share))
    at = np.argsort(mine, kind="stable")[:n]
    return BadDays(
        n,
        float(mine[at].mean() * 100),
        float(other[at].mean() * 100),
        float((other[at] > 0).mean()),
    )


@dataclass(frozen=True)
class Mixed:
    part: float  # of the money in the other thing
    vol_pct: float
    worst_pct: float


def mixed(mine: np.ndarray, other: np.ndarray, part: float) -> Mixed:
    """The same days with `part` of the money in the other thing, put back to that part daily."""
    r = (1 - part) * mine + part * other
    path = np.concatenate([[1.0], np.cumprod(1 + r)])
    fall = drawdown(path)
    return Mixed(part, annual_vol_pct(r) or 0.0, fall.worst_pct if fall else 0.0)
