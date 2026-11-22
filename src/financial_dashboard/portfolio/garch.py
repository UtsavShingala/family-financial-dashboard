"""GARCH(1,1): how big a stock's daily moves are right now, and how unusual today's was. Pure.

Volatility clusters: big days follow big days and calm follows calm. GARCH(1,1) says tomorrow's
variance is a long-run level plus a share (alpha) of today's squared move plus a share (beta)
of today's variance:  s2[t+1] = w + alpha * r[t]^2 + beta * s2[t].

Fitted with variance targeting (w = v * (1 - alpha - beta), v the sample variance), which leaves
two parameters, found by a grid over (alpha, beta) evaluated for every pair at once and then a
finer grid around the best, maximising the Gaussian likelihood. No optimiser library needed, and
the same returns always give the same fit.

What it gives the family: today's move measured in today's own swing size ("a 2.8-sigma day"),
the typical daily swing now against its long-run normal, and how long a stormy spell lasts.
"""

import math
from dataclasses import dataclass

import numpy as np

MIN_RETURNS = 250
FIT_SESSIONS = 1000  # about four years: long enough for a stable fit, short enough to be current


@dataclass(frozen=True)
class Fit:
    alpha: float
    beta: float
    long_run_pct: float  # typical daily move in normal times, %
    now_pct: float  # forecast for the next session, %
    today_move_pct: float  # the last session's move, %
    today_sigma: float  # that move in units of the swing size expected for it (the day before)
    half_life_days: float | None  # how long a shock to the swing size takes to halve
    sessions: int


def _filter(
    r: np.ndarray, alpha: np.ndarray, beta: np.ndarray, v: float
) -> tuple[np.ndarray, np.ndarray]:
    """Variance path for many (alpha, beta) pairs at once: returns (loglik per pair, last s2)."""
    w = v * (1 - alpha - beta)
    s2 = np.full(alpha.shape, v)
    ll = np.zeros(alpha.shape)
    for x in r:
        ll -= 0.5 * (np.log(s2) + x * x / s2)
        s2 = w + alpha * x * x + beta * s2
    return ll, s2


def fit(returns_pct: np.ndarray) -> Fit | None:
    """`returns_pct`: daily log returns in percent, oldest first."""
    r = np.asarray(returns_pct, dtype=float)
    r = r[~np.isnan(r)][-FIT_SESSIONS:]
    if r.size < MIN_RETURNS:
        return None
    r = r - r.mean()
    v = float(r.var())
    if v <= 0:
        return None

    def search(a_grid: np.ndarray, b_grid: np.ndarray) -> tuple[float, float]:
        a, b = np.meshgrid(a_grid, b_grid)
        ok = (a + b) < 0.999
        a, b = a[ok], b[ok]
        ll, _ = _filter(r, a, b, v)
        k = int(np.argmax(ll))
        return float(a[k]), float(b[k])

    a0, b0 = search(np.arange(0.01, 0.31, 0.02), np.arange(0.50, 0.99, 0.02))
    a1, b1 = search(
        np.clip(np.arange(a0 - 0.02, a0 + 0.021, 0.005), 0.001, 0.5),
        np.clip(np.arange(b0 - 0.02, b0 + 0.021, 0.005), 0.3, 0.998),
    )
    alpha, beta = np.array([a1]), np.array([b1])
    # the variance expected for the last session (made the session before), and for the next one
    _, s2_last = _filter(r[:-1], alpha, beta, v)
    s2_next = v * (1 - a1 - b1) + a1 * r[-1] ** 2 + b1 * float(s2_last[0])
    persistence = a1 + b1
    return Fit(
        alpha=round(a1, 3),
        beta=round(b1, 3),
        long_run_pct=round(math.sqrt(v), 2),
        now_pct=round(math.sqrt(s2_next), 2),
        # shown as the ordinary % change people see, not the log return the model works in
        today_move_pct=round(
            math.expm1(float(returns_pct[~np.isnan(returns_pct)][-1]) / 100) * 100, 2
        ),
        today_sigma=round(float(r[-1] / math.sqrt(float(s2_last[0]))), 2),
        half_life_days=round(math.log(0.5) / math.log(persistence), 1)
        if 0 < persistence < 1
        else None,
        sessions=int(r.size),
    )


def describe(sigma: float) -> str:
    """Plain words for how unusual a move was for this stock right now."""
    a = abs(sigma)
    if a >= 3:
        return "very unusual"
    if a >= 2:
        return "unusual"
    if a >= 1:
        return "a normal-sized move"
    return "a quiet day"


def from_prices(values: np.ndarray) -> Fit | None:
    """Fit on a price series (split-safe values, oldest first, NaN where not yet listed)."""
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    if v.size <= MIN_RETURNS:
        return None
    return fit(np.diff(np.log(v)) * 100)


def as_dict(f: Fit | None) -> dict | None:
    if f is None:
        return None
    return {
        "now_pct": f.now_pct,
        "long_run_pct": f.long_run_pct,
        "today_move_pct": f.today_move_pct,
        "today_sigma": f.today_sigma,
        "words": describe(f.today_sigma),
        "half_life_days": f.half_life_days,
        "alpha": f.alpha,
        "beta": f.beta,
        "sessions": f.sessions,
    }
