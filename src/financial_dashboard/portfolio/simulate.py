"""The one-year outlook: today's holdings run through reshuffled stretches of their own past.

Pure: numpy only. It answers "how wide can a year be", not "where will it end". Method:

- Whole days are resampled: every simulated day is a real day on which all the holdings and the
  index fund moved together, so how they move together is kept exactly.
- Days come in runs (the stationary bootstrap of Politis & Romano, 1994): from a random day,
  each next day is the following real day, except that with chance 1 / mean_block it jumps to a
  fresh random day. Runs average `mean_block` sessions, which keeps calm and stormy spells
  together; the size of a day's move has a memory of 10-20 sessions even when its direction has
  none.
- The drift is removed, in two steps. Each column's average daily log return is taken out, so a
  stock that rose all year does not carry that rise into the simulation. Then one common daily
  factor puts the middle simulated year exactly at today's value: a basket of jumpy stocks drifts
  up a little even when none of them does on its own, and multiplying every day by the same
  constant only shifts the fan, it does not change its width. Otherwise a strong past year would
  be printed as the expected next one, which is a forecast in disguise.
- Buy and hold with today's quantities: no rebalancing, no new money, no dividends.

Only summaries leave this module: percentiles, never paths.
"""

from dataclasses import dataclass

import numpy as np

HORIZON = 250  # sessions, about a year
PATHS = 10_000
MEAN_BLOCK = 20  # sessions, about a month
CHUNK = 250  # paths simulated at a time, so peak memory stays small on this machine
PILOT_PATHS = 2_000  # paths used to find the centring factor
QUANTILES = (5, 10, 25, 50, 75, 90, 95)
FAN_QUANTILES = (5, 25, 50, 75, 95)
FAN_STEP = 21  # about a month of sessions between fan points


def stationary_indices(
    n_days: int, n_paths: int, length: int, mean_block: float, rng: np.random.Generator
) -> np.ndarray:
    """Row numbers into the history, one row of `length` per path. Every index is a real day."""
    idx = np.empty((n_paths, length), dtype=np.int32)
    idx[:, 0] = rng.integers(0, n_days, n_paths)
    jump = rng.random((n_paths, length)) < 1.0 / mean_block
    fresh = rng.integers(0, n_days, (n_paths, length))
    for t in range(1, length):
        idx[:, t] = np.where(jump[:, t], fresh[:, t], (idx[:, t - 1] + 1) % n_days)
    return idx


def remove_drift(returns: np.ndarray) -> np.ndarray:
    """Same day-to-day swings, no average trend: each column's mean log return becomes zero."""
    logs = np.log1p(returns)
    return np.expm1(logs - logs.mean(axis=0, keepdims=True))


@dataclass(frozen=True)
class Simulated:
    """Per path: the end value, the worst fall from a high on the way, and monthly values."""

    end: np.ndarray  # (paths,)
    worst_fall_pct: np.ndarray  # (paths,), e.g. -18.2
    fan: np.ndarray  # (paths, checkpoints)
    steps: list[int]  # the session number of each checkpoint


def simulate(
    returns: np.ndarray,
    values0: np.ndarray,
    idx: np.ndarray,
    chunk: int = CHUNK,
    fan_step: int = FAN_STEP,
    daily_factor: float = 1.0,
) -> Simulated:
    """Buy and hold `values0` rupees in each column along each path of day indices. Every day's
    growth is multiplied by `daily_factor` (1 = as it was)."""
    n_paths, length = idx.shape
    steps = list(range(fan_step, length + 1, fan_step))
    if not steps or steps[-1] != length:
        steps.append(length)
    end = np.empty(n_paths)
    worst = np.empty(n_paths)
    fan = np.empty((n_paths, len(steps)))
    total0 = float(values0.sum())
    g32 = ((1.0 + returns) * daily_factor).astype(np.float32)
    v32 = values0.astype(np.float32)
    for a in range(0, n_paths, chunk):
        b = min(a + chunk, n_paths)
        growth = np.cumprod(g32[idx[a:b]], axis=1)  # (c, length, N)
        value = growth @ v32  # (c, length)
        with_start = np.concatenate([np.full((b - a, 1), total0, np.float32), value], axis=1)
        high = np.maximum.accumulate(with_start, axis=1)
        worst[a:b] = ((with_start / high).min(axis=1) - 1.0) * 100.0
        end[a:b] = value[:, -1]
        fan[a:b] = value[:, [s - 1 for s in steps]]
    return Simulated(end=end, worst_fall_pct=worst, fan=fan, steps=steps)


def centred(returns: np.ndarray, values0: np.ndarray, idx: np.ndarray) -> Simulated:
    """`simulate`, shifted by one common daily factor so the middle year ends at today's value.

    The factor comes from a pilot on the first paths; since every path scales by the same
    factor**t, the shift moves the whole fan and leaves its width alone."""
    length = idx.shape[1]
    total = float(values0.sum())
    pilot = simulate(returns, values0, idx[:PILOT_PATHS])
    factor = (total / float(np.median(pilot.end))) ** (1.0 / length)
    full = simulate(returns, values0, idx, daily_factor=factor)
    # The pilot's median is an estimate, so finish the job exactly on all the paths: a further
    # common factor c**(t / length) moves every path's value at session t by the same amount,
    # which puts the middle end value exactly at today. The worst falls are left as simulated;
    # a residual shift of well under 1% over a year cannot move them visibly.
    c = total / float(np.median(full.end))
    scale = np.array([c ** (s / length) for s in full.steps])
    return Simulated(
        end=full.end * c, worst_fall_pct=full.worst_fall_pct, fan=full.fan * scale, steps=full.steps
    )


def summarise(sim: Simulated, value_now: float) -> dict:
    """Percentiles of where a year ends, the average of the worst 5 in 100, and the falls."""
    q = np.percentile(sim.end, QUANTILES)
    worst5 = sim.end[sim.end <= q[0]]
    return {
        "value_now": round(value_now, 2),
        "end": {f"p{k:02d}": round(float(v), 2) for k, v in zip(QUANTILES, q, strict=True)},
        "worst5_avg": round(float(worst5.mean()), 2) if len(worst5) else None,
        "fall_median_pct": round(float(np.median(sim.worst_fall_pct)), 2),
        "fall_bad_pct": round(float(np.percentile(sim.worst_fall_pct, 5)), 2),
        "down_years": int(round(float((sim.end < value_now).mean()) * 100)),
    }


def fan_points(sim: Simulated) -> list[dict]:
    q = np.percentile(sim.fan, FAN_QUANTILES, axis=0)  # (quantiles, checkpoints)
    return [
        {"step": s, **{f"p{k:02d}": round(float(q[n, i]), 2) for n, k in enumerate(FAN_QUANTILES)}}
        for i, s in enumerate(sim.steps)
    ]


# --- stress replays: real stretches of the past, applied to today's basket -----------------


def replay(returns: np.ndarray, values0: np.ndarray, start: int, stop: int) -> dict:
    """Today's rupees through rows start..stop-1 of the history, in order. The change at the end
    and at the worst point on the way."""
    growth = np.cumprod(1.0 + returns[start:stop], axis=0)
    value = growth @ values0
    total0 = float(values0.sum())
    low = int(np.argmin(value))
    return {
        "end_change": round(float(value[-1] - total0), 2),
        "end_pct": round(float(value[-1] / total0 - 1) * 100, 2),
        "worst_change": round(float(min(value[low], total0) - total0), 2),
        "worst_pct": round(float(min(value[low], total0) / total0 - 1) * 100, 2),
        "worst_at": start + low,
    }


def worst_stretch(market: np.ndarray, length: int) -> tuple[int, int] | None:
    """Rows (start, stop) of the market's worst run of `length` sessions on record."""
    if len(market) < length:
        return None
    logs = np.log1p(np.nan_to_num(market))
    run = np.convolve(logs, np.ones(length), mode="valid")
    start = int(np.argmin(run))
    return start, start + length
