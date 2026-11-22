"""Risk arithmetic for the portfolio. Pure: numpy only, no database, no clock.

Every measure reads whatever price history exists. Nothing assumes a one-year window or a
start date, so a longer backfill later changes the numbers, not the code. Each result carries
its span so the page can say what it is based on.

Words, not advice: these describe how the holdings have moved. None of them is a forecast.
"""

from dataclasses import dataclass
from datetime import date

import numpy as np

from financial_dashboard.portfolio.performance import Series

TRADING_DAYS = 250
# A holding with fewer sessions of its own is too young to estimate from: it is left out of the
# shared measures and named on the page, instead of being guessed at.
MIN_OWN_SESSIONS = 40
# Beta on weekly returns (thin small-caps have stale daily closes, which drags a daily beta
# towards zero). Shown only with a year of weeks and a fit that explains something.
BETA_MIN_WEEKS = 52
BETA_MIN_R2 = 0.1
# "Moves together": groups are merged while their average correlation is at least this.
GROUP_MIN_CORR = 0.5
# The market's bad days: its worst tenth of sessions.
BAD_DAY_SHARE = 0.10
# Market mood: today's 20-session swing size against every 20-session window on record.
MOOD_WINDOW = 20
MOOD_MIN_SESSIONS = 120
CALM_BELOW_PCTILE, STORMY_FROM_PCTILE = 30.0, 75.0


# --- aligning prices -----------------------------------------------------------------------


def price_matrix(days: list[date], series: list[Series]) -> np.ndarray:
    """T x N adjusted closes on a shared calendar. NaN before a company's first price; a day it
    did not trade carries its last close (its return that day is 0)."""
    out = np.full((len(days), len(series)), np.nan)
    for j, s in enumerate(series):
        if not s:
            continue
        for t, d in enumerate(days):
            px = s.at(d)
            if px is not None:
                out[t, j] = px
    return out


def simple_returns(prices: np.ndarray) -> np.ndarray:
    """Row t is the move from t-1 to t, so there is one row fewer than prices. NaN where either
    side has no price."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return prices[1:] / prices[:-1] - 1.0


def fill_before_listing(
    returns: np.ndarray,
    market: np.ndarray,
    min_own: int = MIN_OWN_SESSIONS,
    rng: np.random.Generator | None = None,
) -> tuple[np.ndarray, list[int], list[int]]:
    """Give a young holding a past, from the market, so the crash days stay in the sample.

    Before its first price, a holding's return is `beta * market` (fitted on its own days), plus,
    when `rng` is given, one of its own leftover moves drawn at random, so the filled past is as
    jumpy as the stock and not smoother. Without `rng` the fill is the plain market-model line,
    which is what a chart should draw.

    Returns (filled returns, the columns that were filled, the columns left out). A column with
    fewer than `min_own` real sessions is left out entirely, never invented.
    """
    out = returns.copy()
    filled, left_out = [], []
    for j in range(returns.shape[1]):
        col = returns[:, j]
        own = ~np.isnan(col) & ~np.isnan(market)
        missing = np.isnan(col)
        if own.sum() < min_own:
            left_out.append(j)
            continue
        if not missing.any():
            continue
        b = _slope(col[own], market[own])
        resid = col[own] - b * market[own]
        fill = b * np.nan_to_num(market[missing])
        if rng is not None:
            fill = fill + rng.choice(resid, size=missing.sum())
        out[missing, j] = fill
        filled.append(j)
    return out, filled, left_out


def backcast_prices(returns: np.ndarray, last_prices: np.ndarray) -> np.ndarray:
    """Prices that end at `last_prices` and move by `returns`: the path today's shares took."""
    growth = np.cumprod(1.0 + returns[::-1], axis=0)[::-1]  # product of moves from t+1 to the end
    before = last_prices / growth  # the price before each move
    return np.vstack([before, last_prices[None, :]])


# --- falls from a high ---------------------------------------------------------------------


@dataclass(frozen=True)
class Drawdown:
    worst_pct: float  # the deepest fall from a high, e.g. -23.4
    peak: int  # index of the high before it
    trough: int  # index of its lowest point
    recovered: int | None  # first index back at the old high, None if not yet
    current_pct: float  # how far below its highest point the last value is
    high: int  # index of the highest point so far


def underwater(values: np.ndarray) -> np.ndarray:
    """Per point: % below the highest value so far (0 at a new high)."""
    return (values / np.maximum.accumulate(values) - 1.0) * 100.0


def drawdown(values: np.ndarray) -> Drawdown | None:
    if len(values) < 2 or np.isnan(values).any():
        return None
    dd = underwater(values)
    trough = int(np.argmin(dd))
    peak = int(np.argmax(values[: trough + 1]))
    back = np.nonzero(values[trough:] >= values[peak])[0]
    recovered = trough + int(back[0]) if trough > peak and len(back) else None
    return Drawdown(
        worst_pct=round(float(dd[trough]), 2),
        peak=peak,
        trough=trough,
        recovered=recovered,
        current_pct=round(float(dd[-1]), 2),
        high=int(np.argmax(values)),
    )


# --- moving with the market ----------------------------------------------------------------


def weekly_log_returns(days: list[date], prices: np.ndarray) -> np.ndarray:
    """Week-on-week log returns from the last close of each ISO week. Weeks x N."""
    keys = [d.isocalendar()[:2] for d in days]
    last_of_week = [t for t in range(len(days)) if t == len(days) - 1 or keys[t + 1] != keys[t]]
    weekly = prices[last_of_week]
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.log(weekly[1:] / weekly[:-1])


def _slope(y: np.ndarray, x: np.ndarray) -> float:
    vx = float(np.var(x))
    return float(np.cov(y, x, bias=True)[0, 1] / vx) if vx > 0 else 0.0


def beta(stock: np.ndarray, market: np.ndarray) -> tuple[float, float, int] | None:
    """(beta, R², points) on the weeks both have, or None when there is too little to fit."""
    ok = ~np.isnan(stock) & ~np.isnan(market)
    n = int(ok.sum())
    if n < 3:
        return None
    y, x = stock[ok], market[ok]
    b = _slope(y, x)
    c = np.corrcoef(y, x)[0, 1] if np.std(y) > 0 and np.std(x) > 0 else 0.0
    return round(b, 3), round(float(c * c), 3), n


def annual_vol_pct(returns: np.ndarray) -> float | None:
    r = returns[~np.isnan(returns)]
    return round(float(np.std(r, ddof=1) * np.sqrt(TRADING_DAYS) * 100), 2) if len(r) > 2 else None


# --- risk share and diversification --------------------------------------------------------


def risk_shares(weights: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Each holding's share of the portfolio's swings (Euler contributions). They sum to 1.

    A holding can carry more of the risk than of the money: a jumpy stock that moves with the
    rest counts for more than its weight, a calm one that moves on its own for less.
    """
    marginal = cov @ weights
    total = float(weights @ marginal)
    return weights * marginal / total if total > 0 else np.zeros_like(weights)


def money_spread(weights: np.ndarray) -> float:
    """1 / sum of squared weights: "spread like N equal-sized holdings"."""
    s = float(np.sum(weights**2))
    return 1.0 / s if s > 0 else 0.0


def independent_bets(weights: np.ndarray, cov: np.ndarray) -> float:
    """The squared diversification ratio: "moves like N unrelated stocks".

    DR = (sum of each holding's own swing, weighted) / (the portfolio's swing). With N equal,
    equally jumpy stocks and one common correlation rho, DR² = N / (1 + (N-1) rho), which can
    never pass 1 / rho however many stocks are added.
    """
    sig = np.sqrt(np.clip(np.diag(cov), 0, None))
    port = float(np.sqrt(max(weights @ cov @ weights, 0.0)))
    return float((weights @ sig / port) ** 2) if port > 0 else 0.0


def correlation(cov: np.ndarray) -> np.ndarray:
    sig = np.sqrt(np.clip(np.diag(cov), 1e-18, None))
    c = cov / np.outer(sig, sig)
    np.fill_diagonal(c, 1.0)
    return np.clip(c, -1.0, 1.0)


def average_correlation(corr: np.ndarray) -> float:
    n = corr.shape[0]
    if n < 2:
        return 0.0
    return float((corr.sum() - n) / (n * (n - 1)))


def groups(corr: np.ndarray, min_corr: float = GROUP_MIN_CORR) -> list[list[int]]:
    """Holdings that move together, by average linkage: two groups merge while the average
    correlation across them is at least `min_corr`. Only groups of two or more are returned,
    biggest first. Small enough (under 100 holdings) to do directly."""
    clusters = [[i] for i in range(corr.shape[0])]
    while len(clusters) > 1:
        best, pair = min_corr, None
        for a in range(len(clusters)):
            for b in range(a + 1, len(clusters)):
                link = float(corr[np.ix_(clusters[a], clusters[b])].mean())
                if link >= best:
                    best, pair = link, (a, b)
        if pair is None:
            break
        a, b = pair
        clusters[a] = clusters[a] + clusters[b]
        del clusters[b]
    return sorted((sorted(c) for c in clusters if len(c) > 1), key=len, reverse=True)


def top_partners(corr: np.ndarray, i: int, k: int = 3, min_corr: float = 0.3) -> list[int]:
    """The k holdings that move most with holding i, if they move with it at all."""
    order = [j for j in np.argsort(-corr[i]) if j != i and corr[i, j] >= min_corr]
    return [int(j) for j in order[:k]]


# --- market mood ---------------------------------------------------------------------------


def mood(values: np.ndarray) -> dict | None:
    """How big the market's daily swings are now, against every stretch on record, and how far
    it is below its high. Two numbers, no model."""
    values = values[~np.isnan(values)]
    if len(values) < MOOD_MIN_SESSIONS:
        return None
    r = values[1:] / values[:-1] - 1.0
    windows = np.lib.stride_tricks.sliding_window_view(r, MOOD_WINDOW)
    vols = windows.std(axis=1, ddof=1) * np.sqrt(TRADING_DAYS) * 100
    now = float(vols[-1])
    pctile = float((vols <= now).mean() * 100)
    label = (
        "calm"
        if pctile < CALM_BELOW_PCTILE
        else "stormy"
        if pctile >= STORMY_FROM_PCTILE
        else "normal"
    )
    return {
        "label": label,
        "swing_pct": round(now, 1),
        "percentile": round(pctile),
        "below_high_pct": round(float(values[-1] / values.max() - 1) * 100, 2),
        "sessions": int(len(values)),
    }
