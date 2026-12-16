"""Can a model forecast tomorrow better than something simple? Baselines, scores and tests. Pure.

Two questions, asked apart because their answers differ:
- how big will tomorrow's move be (volatility)? Judged against GARCH(1,1), which the app uses.
- what will tomorrow's price be? Judged against "the same as today", which is very hard to beat.

Everything is walk-forward: a model is fitted on the past, forecasts the next stretch day by day,
then is fitted again with that stretch added. Nothing about a day is used before its close: not
in training, not in scaling, not in choosing settings.
"""

import math
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np

LOOKBACK = 22  # sessions a network sees, about a month
FIRST_TRAIN = 500  # sessions before the first forecast, about two years
REFIT_EVERY = 125  # sessions each fit forecasts, about six months
EWMA = 0.94  # RiskMetrics' decay
TINY = 1e-6
ALPHA = 0.05


@dataclass(frozen=True)
class Asset:
    """One series. Index t is a session; every array has the same length."""

    symbol: str
    close: np.ndarray  # split-safe
    spread: np.ndarray  # log(high / low)

    @property
    def r(self) -> np.ndarray:
        """Daily log return in percent; the first is 0."""
        return np.concatenate([[0.0], np.diff(np.log(self.close)) * 100])

    @property
    def range_var(self) -> np.ndarray:
        """Parkinson's variance from the day's high and low, in percent squared."""
        return np.maximum((self.spread * 100) ** 2 / (4 * math.log(2)), TINY)


def folds(n: int, first: int = FIRST_TRAIN, step: int = REFIT_EVERY) -> Iterator[tuple[int, int]]:
    """(start, stop) of each stretch of forecast days. The fit before it uses days < start."""
    for start in range(first, n, step):
        yield start, min(start + step, n)


# --- tomorrow's variance: each returns h where h[t] is the forecast for day t, made at t-1 -----


def rolling_variance(r: np.ndarray, window: int = 60) -> np.ndarray:
    h = np.full(r.size, np.nan)
    c1, c2 = np.cumsum(np.insert(r, 0, 0.0)), np.cumsum(np.insert(r * r, 0, 0.0))
    for t in range(window, r.size):
        m = (c1[t] - c1[t - window]) / window
        h[t] = (c2[t] - c2[t - window]) / window - m * m
    return np.maximum(h, TINY)


def ewma_variance(r: np.ndarray, decay: float = EWMA) -> np.ndarray:
    h = np.empty(r.size)
    h[0] = r[: min(60, r.size)].var() + TINY
    for t in range(1, r.size):
        h[t] = decay * h[t - 1] + (1 - decay) * r[t - 1] ** 2
    return np.maximum(h, TINY)


def garch_variance(r: np.ndarray, v: float, alpha: float, beta: float, mean: float) -> np.ndarray:
    """GARCH(1,1) run over the whole series with parameters fitted on the past."""
    h = np.empty(r.size)
    h[0] = v
    w = v * (1 - alpha - beta)
    for t in range(1, r.size):
        h[t] = w + alpha * (r[t - 1] - mean) ** 2 + beta * h[t - 1]
    return np.maximum(h, TINY)


def har_variance(r: np.ndarray, rv: np.ndarray, start: int) -> np.ndarray:
    """Corsi's HAR on the log of the day's range variance: yesterday, last week, last month.
    Fitted on days < start, then scaled to the squared returns of those days, since a range misses
    the overnight gap. The scale is the one the QLIKE loss itself would choose, the average of
    r^2 / h: matching the averages instead let a few freak highs and lows in the funds' files
    shrink every other day's forecast (found after the first run, 16 Dec 2026)."""
    x = np.log(rv)
    c = np.cumsum(np.insert(x, 0, 0.0))

    def mean(k: int) -> np.ndarray:
        out = np.full(x.size, np.nan)
        out[k:] = (c[k:-1] - c[: -k - 1]) / k if k < x.size else np.nan
        return out

    f = np.column_stack([np.ones(x.size), mean(1), mean(5), mean(22)])
    train = np.arange(22, start)
    coef, *_ = np.linalg.lstsq(f[train], x[train], rcond=None)
    h = np.exp(f @ coef)
    h *= (r[train] ** 2 / h[train]).mean()
    return np.maximum(h, TINY)


# --- tomorrow's price, as a return in percent; "same as today" is simply 0 ---------------------


def moving_average_return(close: np.ndarray, window: int = 5) -> np.ndarray:
    """What "tomorrow is the average of the last five days" says about tomorrow's return."""
    out = np.full(close.size, np.nan)
    c = np.cumsum(np.insert(close, 0, 0.0))
    for t in range(window, close.size):
        out[t] = math.log((c[t] - c[t - window]) / window / close[t - 1]) * 100
    return out


def past_average_return(r: np.ndarray, start: int) -> np.ndarray:
    return np.full(r.size, r[1:start].mean())


# --- what a network is shown ------------------------------------------------------------------


def windows(features: np.ndarray, days: np.ndarray, lookback: int = LOOKBACK) -> np.ndarray:
    """For each day, the `lookback` rows before it (never the day itself)."""
    return np.stack([features[d - lookback : d] for d in days])


def scale(features: np.ndarray, start: int) -> np.ndarray:
    """Centre and scale every column by its values on days < start."""
    past = features[1:start]
    return (features - past.mean(axis=0)) / (past.std(axis=0) + 1e-9)


# --- scores -----------------------------------------------------------------------------------


def qlike(h: np.ndarray, r: np.ndarray) -> np.ndarray:
    """The loss for a variance forecast that ranks models correctly although the true variance is
    never seen (Patton, 2011). Lower is better; only differences mean anything."""
    return np.log(h) + r * r / h


def expected_size(h: np.ndarray) -> np.ndarray:
    """The average size of a move, in percent, when its variance is h."""
    return np.sqrt(h * 2 / math.pi)


@dataclass(frozen=True)
class Test:
    """Diebold-Mariano: is the average difference in loss more than luck?"""

    gain: float  # the baseline's loss minus the model's: above zero, the model was better
    stat: float
    p: float  # two-sided


def diebold_mariano(model: np.ndarray, base: np.ndarray) -> Test:
    """On daily losses. The variance allows for neighbouring days being alike (Newey-West)."""
    d = np.asarray(base, float) - np.asarray(model, float)
    n, m = d.size, float(d.mean())
    e = d - m
    lags = max(1, int(n ** (1 / 3)))
    var = float(e @ e) / n
    for k in range(1, lags + 1):
        var += 2 * (1 - k / (lags + 1)) * float(e[k:] @ e[:-k]) / n
    if var <= 1e-18:
        return Test(round(m, 6), 0.0, 1.0)
    stat = m / math.sqrt(var / n)
    return Test(m, stat, math.erfc(abs(stat) / math.sqrt(2)))


def verdict(pooled: Test, better_in: int, series: int) -> str:
    """Fixed before any result was seen. "Better" needs both a difference that is not luck over
    all series together, and the same sign in at least four out of five of them."""
    if pooled.p < ALPHA and pooled.gain > 0 and better_in >= math.ceil(0.8 * series):
        return "better"
    if pooled.p < ALPHA and pooled.gain < 0:
        return "worse"
    return "no real difference"


def hit_rate(predicted: np.ndarray, actual: np.ndarray) -> float | None:
    """How often the direction was right, on days that moved and where a direction was given."""
    m = (predicted != 0) & (actual != 0)
    return float((np.sign(predicted[m]) == np.sign(actual[m])).mean()) if m.any() else None
