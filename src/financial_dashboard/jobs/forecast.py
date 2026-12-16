"""The Forecast lab's run: every model on every series, walk-forward, scored and stored.

On demand (`financial-dashboard forecast`), never scheduled: about ten minutes of CPU, and the
answer does not change from one day to the next. The design (series, folds, models, the rule for
a verdict) was fixed before the first run; see research/forecast.py.
"""

import logging
import subprocess
from datetime import UTC, datetime

import numpy as np
from sqlalchemy import select

from financial_dashboard.db.models import DailyBar, ForecastRun
from financial_dashboard.db.session import session
from financial_dashboard.portfolio import garch
from financial_dashboard.portfolio.performance import Bar, Series
from financial_dashboard.research import forecast as fc

log = logging.getLogger(__name__)

SYMBOLS = (
    ("GOLDBEES", "Gold (GOLDBEES)"),
    ("NIFTYBEES", "Nifty 50 (NIFTYBEES)"),
    ("TCS", "TCS"),
    ("ITC", "ITC"),
    ("SBIN", "State Bank of India"),
)
VOLATILITY = {
    "garch": "GARCH (what the app uses)",
    "rolling": "Average of the last 60 days",
    "ewma": "RiskMetrics (recent days count more)",
    "har": "HAR (day, week, month ranges)",
    "lstm": "LSTM network",
    "gru": "GRU network",
}
PRICE = {
    "same": "Same as today",
    "average": "Today plus the past average gain",
    "moving": "Average of the last 5 days",
    "lstm": "LSTM on returns",
    "gru": "GRU on returns",
    "lstm_level": "LSTM on the price itself (the usual tutorial)",
}


# what changed after a result had been seen, and why: shown on the page
NOTES = [
    "The first run (16 Dec 2026, commit 19c6ca4) showed HAR failing on the two funds alone. Freak "
    "highs and lows in their price files had thrown off how it was scaled. Only that step was "
    "corrected; every other method, the networks included, is exactly as first run."
]


def load(symbol: str) -> tuple[fc.Asset, list]:
    with session() as s:
        rows = s.execute(
            select(DailyBar.date, DailyBar.close, DailyBar.prev_close, DailyBar.high, DailyBar.low)
            .where(DailyBar.symbol == symbol, DailyBar.close.is_not(None))
            .order_by(DailyBar.date)
        ).all()
    series = Series([Bar(r.date, r.close, r.prev_close) for r in rows])
    spread = np.array(
        [np.log(r.high / r.low) if r.high and r.low and r.high > r.low else 0.0 for r in rows]
    )
    return fc.Asset(symbol, np.array(series.values), spread), [r.date for r in rows]


def volatility(a: fc.Asset, networks) -> dict[str, np.ndarray]:
    """Model -> h, the variance forecast for each day from FIRST_TRAIN on."""
    r, rv, n = a.r, a.range_var, a.close.size
    out = {k: np.full(n, np.nan) for k in VOLATILITY}
    rolling, ewma = fc.rolling_variance(r), fc.ewma_variance(r)
    raw = np.column_stack([r, np.abs(r), np.log(rv)])
    for start, stop in fc.folds(n):
        now = slice(start, stop)
        out["rolling"][now], out["ewma"][now] = rolling[now], ewma[now]
        past = r[1:start]
        f = garch.fit(past)
        v = float(past[-garch.FIT_SESSIONS :].var())
        mean = float(past[-garch.FIT_SESSIONS :].mean())
        alpha, beta = (f.alpha, f.beta) if f else (0.05, 0.90)
        out["garch"][now] = fc.garch_variance(r, v, alpha, beta, mean)[now]
        out["har"][now] = fc.har_variance(r, rv, start)[now]
        x = fc.scale(raw, start)
        train, test = np.arange(fc.LOOKBACK + 1, start), np.arange(start, stop)
        for kind in ("lstm", "gru"):
            logh = networks.fit_predict(
                kind, "variance", fc.windows(x, train), r[train], fc.windows(x, test)
            )
            out[kind][now] = np.exp(logh)
    return out


def price(a: fc.Asset, networks) -> dict[str, np.ndarray]:
    """Model -> the forecast of each day's return, in percent."""
    r, n = a.r, a.close.size
    out = {k: np.full(n, np.nan) for k in PRICE}
    moving, logp = fc.moving_average_return(a.close), np.log(a.close)
    raw = np.column_stack([r, np.abs(r)])
    for start, stop in fc.folds(n):
        now = slice(start, stop)
        out["same"][now] = 0.0
        out["moving"][now] = moving[now]
        out["average"][now] = fc.past_average_return(r, start)[now]
        train, test = np.arange(fc.LOOKBACK + 1, start), np.arange(start, stop)
        x = fc.scale(raw, start)
        for kind in ("lstm", "gru"):
            out[kind][now] = networks.fit_predict(
                kind, "price", fc.windows(x, train), r[train], fc.windows(x, test)
            )
        # the tutorial way: learn the price level itself, squeezed into 0-1 by the past's range
        low, high = a.close[:start].min(), a.close[:start].max()
        level = ((a.close - low) / (high - low))[:, None]
        guess = networks.fit_predict(
            "lstm", "price", fc.windows(level, train), level[train, 0], fc.windows(level, test)
        )
        back = np.maximum(guess * (high - low) + low, low * 0.01)
        out["lstm_level"][now] = (np.log(back) - logp[test - 1]) * 100
    return out


def compare(
    forecasts: dict[str, dict[str, np.ndarray]],
    actual: dict[str, np.ndarray],
    loss,
    base: str,
    labels: dict[str, str],
    extra,
) -> list[dict]:
    """One row per model: its scores on each series, and the pooled test against `base`."""
    at = slice(fc.FIRST_TRAIN, None)
    rows = []
    for model, label in labels.items():
        each, gains = {}, []
        for symbol, by in forecasts.items():
            y = actual[symbol][at]
            m, b = loss(by[model][at], y), loss(by[base][at], y)
            t = fc.diebold_mariano(m, b)
            gains.append(b - m)
            each[symbol] = {"gain": round(t.gain, 4), "p": round(t.p, 4)} | extra(by[model][at], y)
        if model == base:
            rows.append({"model": model, "label": label, "each": each, "verdict": "the yardstick"})
            continue
        # every series has the same calendar, so a day's average gain is one observation
        pooled = fc.diebold_mariano(-np.mean(gains, axis=0), np.zeros(gains[0].size))
        better = sum(1 for x in each.values() if x["gain"] > 0)
        rows.append(
            {
                "model": model,
                "label": label,
                "each": each,
                "gain": round(pooled.gain, 4),
                "p": round(pooled.p, 4),
                "better_in": better,
                "verdict": fc.verdict(pooled, better, len(each)),
            }
        )
    return rows


def _size_scores(h: np.ndarray, r: np.ndarray) -> dict:
    """In words a reader can use: how far the forecast size was from the real one, in points."""
    return {"miss": round(float(np.abs(fc.expected_size(h) - np.abs(r)).mean()), 4)}


def _price_scores(f: np.ndarray, r: np.ndarray) -> dict:
    hit = fc.hit_rate(f, r)
    return {
        "rmse": round(float(np.sqrt(((f - r) ** 2).mean())), 4),
        "mae": round(float(np.abs(f - r).mean()), 4),
        "hit": round(hit, 4) if hit is not None else None,
    }


def _version() -> str | None:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
        )
    except OSError:
        return None
    return done.stdout.strip() or None


def run() -> dict:
    from financial_dashboard.research import networks  # torch is optional, and slow to import

    vol, px, actual, days = {}, {}, {}, []
    for symbol, _ in SYMBOLS:
        a, days = load(symbol)
        actual[symbol] = a.r
        vol[symbol] = volatility(a, networks)
        px[symbol] = price(a, networks)
        log.info("forecast: %s done", symbol)
    sizes = {a.size for a in actual.values()}
    if len(sizes) != 1:
        raise RuntimeError(f"the series do not share a calendar: {sizes}")
    ups = {s: float((r[fc.FIRST_TRAIN :] > 0).mean()) for s, r in actual.items()}
    results = {
        "volatility": compare(vol, actual, fc.qlike, "garch", VOLATILITY, _size_scores),
        "price": compare(px, actual, lambda f, r: (f - r) ** 2, "same", PRICE, _price_scores),
        "days_up": {s: round(v, 4) for s, v in ups.items()},
    }
    n = sizes.pop()
    params = {
        "symbols": [{"symbol": s, "name": name} for s, name in SYMBOLS],
        "from": days[fc.FIRST_TRAIN].isoformat(),
        "to": days[-1].isoformat(),
        "trained_from": days[0].isoformat(),
        "days": n - fc.FIRST_TRAIN,
        "fits": len(list(fc.folds(n))),
        "refit_every": fc.REFIT_EVERY,
        "lookback": fc.LOOKBACK,
        "hidden": networks.HIDDEN,
        "seeds": len(networks.SEEDS),
        "alpha": fc.ALPHA,
        "notes": NOTES,
    }
    with session() as s:
        s.add(
            ForecastRun(
                ran_at=datetime.now(UTC), code_version=_version(), params=params, results=results
            )
        )
    return {
        "days": params["days"],
        **{
            f"{part}_{r['model']}": r["verdict"]
            for part in ("volatility", "price")
            for r in results[part]
        },
    }
