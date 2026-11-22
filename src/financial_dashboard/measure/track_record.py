"""How often a warning was right in the past, said honestly. Pure: numbers in, numbers out.

A hit rate alone means little: in a falling month nearly every stock trails. So each rule's hit
rate sits next to the base rate (the same outcome for every stock in the universe on the same
dates), with a range around it, and a shuffle test: the flags are moved at random among that
month's stocks, keeping each month's count, a thousand times. If the real hit rate does not beat
95% of the shuffled ones, the rule did no better than picking the same number of stocks at random.

Flags cluster in time (a bad month flags hundreds of stocks at once), which makes the textbook
Wilson interval too narrow, so a month-clustered bootstrap is computed as well and the wider of
the two is reported.
"""

import math
from dataclasses import dataclass

import numpy as np

MIN_FLAGS, MIN_MONTHS = 30, 12  # below these: "not enough cases"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for k hits in n tries, as fractions."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, mid - half), min(1.0, mid + half))


@dataclass(frozen=True)
class Record:
    n_flags: int
    n_months: int
    hits: int
    hit_rate: float | None
    base_rate: float | None
    lift: float | None
    low: float | None  # the range around the hit rate (fractions)
    high: float | None
    shuffle_p95: float | None  # 95th percentile of hit rates with the flags shuffled
    beats_random: bool | None
    median_excess: float | None  # flagged stocks' median excess return, points
    enough: bool


def score(
    month: np.ndarray,
    flagged: np.ndarray,
    hit: np.ndarray,
    excess: np.ndarray,
    rng: np.random.Generator,
    shuffles: int = 1000,
    boots: int = 1000,
) -> Record:
    """`month`, `flagged`, `hit`, `excess` are aligned per (stock, month) case; `flagged` and
    `hit` are booleans. The base rate is the hit rate over every case in the same months."""
    n = int(flagged.sum())
    months_flagged = np.unique(month[flagged])
    base = float(hit.mean()) if hit.size else None
    if n == 0:
        return Record(0, 0, 0, None, base, None, None, None, None, None, None, False)
    k = int(hit[flagged].sum())
    rate = k / n
    lo, hi = wilson(k, n)

    # month-clustered bootstrap of the hit rate: resample whole months
    groups = {
        m: (int(hit[flagged & (month == m)].sum()), int((flagged & (month == m)).sum()))
        for m in months_flagged
    }
    keys = np.array(list(groups))
    hk = np.array([groups[m][0] for m in keys])
    hn = np.array([groups[m][1] for m in keys])
    picks = rng.integers(0, len(keys), (boots, len(keys)))
    boot = hk[picks].sum(axis=1) / np.maximum(hn[picks].sum(axis=1), 1)
    blo, bhi = np.percentile(boot, [2.5, 97.5])
    lo, hi = min(lo, float(blo)), max(hi, float(bhi))

    # Shuffle within each month, keeping each month's number of flags. Drawing c flagged stocks
    # at random from a month of m stocks with K hits gives a hypergeometric number of hits, so
    # the thousand shuffles are drawn directly instead of permuting stocks one by one.
    ms = np.unique(month)
    m_size = np.array([int((month == m).sum()) for m in ms])
    m_hits = np.array([int(hit[month == m].sum()) for m in ms])
    m_flags = np.array([int(flagged[month == m].sum()) for m in ms])
    keep = m_flags > 0
    draws = rng.hypergeometric(
        m_hits[keep], m_size[keep] - m_hits[keep], m_flags[keep], size=(shuffles, int(keep.sum()))
    )
    sims = draws.sum(axis=1) / n
    p95 = float(np.percentile(sims, 95))

    return Record(
        n_flags=n,
        n_months=len(months_flagged),
        hits=k,
        hit_rate=rate,
        base_rate=base,
        lift=rate / base if base else None,
        low=lo,
        high=hi,
        shuffle_p95=p95,
        beats_random=rate > p95,
        median_excess=float(np.median(excess[flagged])) if n else None,
        enough=n >= MIN_FLAGS and len(months_flagged) >= MIN_MONTHS,
    )
