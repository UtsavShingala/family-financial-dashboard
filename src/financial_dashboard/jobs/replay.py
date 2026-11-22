"""Replay the price rules of the health check on history, and score how often they were right.

Method (docs/03 §6):
- On the last session of each month, from the first month with a full year of history, take the
  500 most traded equity stocks of that day, so companies that later collapsed or were delisted
  are in the sample, not only today's survivors.
- For each, run the real health.check() on the prices known that evening (the last 260 sessions
  up to that day, nothing later), and note which price warnings fire.
- The outcome starts at the next day's close, when the family would act: over 20, 60 and 120
  sessions, the stock's return minus the Nifty fund's, and whether it fell 15% or more from that
  close at some point. A delisted stock keeps its last close.
- measure.track_record scores each rule against the base rate of all stocks in the same months,
  with a range and a shuffle test, for the whole period and for 2020-23 and 2024-26 apart.

Only price rules can be replayed: the accounts, the owners and the family's own buy prices have
no history on record yet. The replay is run on demand (`financial-dashboard replay`), not nightly.
"""

import logging
import subprocess
from datetime import UTC, date, datetime

import numpy as np
from sqlalchemy import text

from financial_dashboard.db.models import ReplayRun
from financial_dashboard.db.session import session
from financial_dashboard.measure.track_record import score
from financial_dashboard.portfolio.health import HoldingFacts, check
from financial_dashboard.portfolio.performance import Bar, Series

log = logging.getLogger(__name__)

BENCHMARK = "NIFTYBEES"
UNIVERSE = 500
MIN_HISTORY = 250  # sessions a stock needs before it can be judged
VIEW = 260  # sessions of history the rules see (they use at most the last 250)
TURNOVER_WINDOW = 60
WINDOWS = (20, 60, 120)
TRAIL_POINTS, FALL_PCT = 5.0, 15.0
SPLIT = date(2024, 1, 1)
SEED = 20261122

CAUTION = {
    "below_long_avg": "Below its 200-day average",
    "weak_both_avgs": "Below both averages, short under long",
    "far_from_high": "25%+ below its high",
    "lags_index": "10+ points behind the market over 3 months",
}
GOOD = {
    "above_long_avg": "Above its 200-day average",
    "near_high": "Within 5% of its high",
    "beats_index": "10+ points ahead of the market over 3 months",
}

_ROWS_SQL = text(
    """
    select symbol, date, close, prev_close, coalesce(turnover_lacs, 0)
    from daily_bar
    where close is not null
      and ((series = 'EQ' and (isin is null or isin like 'INE%')) or symbol = 'NIFTYBEES')
    order by symbol, date
    """
)


def _view(days: list[date], values: np.ndarray) -> Series:
    """A Series over already-adjusted values, without rebuilding the chain."""
    keep = ~np.isnan(values)
    s = Series([])
    s.days = [d for d, k in zip(days, keep, strict=True) if k]
    s.values = values[keep].tolist()
    return s


def _load(cal_index: dict[date, int], T: int):
    """Adjusted closes and turnover on the calendar, one column per symbol, streamed by symbol."""
    prices: list[np.ndarray] = []
    turnover: list[np.ndarray] = []
    symbols: list[str] = []

    def flush(sym: str, bars: list[Bar], turn: list[tuple[date, float]]) -> None:
        series = Series(bars)
        col = np.full(T, np.nan)
        for d, v in zip(series.days, series.values, strict=True):
            i = cal_index.get(d)
            if i is not None:
                col[i] = v
        # carry a price over days the stock did not trade, but not past its last trade
        idx = np.flatnonzero(~np.isnan(col))
        if idx.size < MIN_HISTORY:
            return
        first, last = idx[0], idx[-1]
        seg = col[first : last + 1]
        filled = np.maximum.accumulate(np.where(np.isnan(seg), 0, np.arange(seg.size)))
        col[first : last + 1] = seg[filled]
        tcol = np.zeros(T)
        for d, v in turn:
            i = cal_index.get(d)
            if i is not None:
                tcol[i] = v
        prices.append(col)
        turnover.append(tcol)
        symbols.append(sym)

    with session() as s:
        result = s.execute(_ROWS_SQL.execution_options(yield_per=20_000, stream_results=True))
        current, bars, turn = None, [], []
        for sym, d, close, prev, tv in result:
            if sym != current:
                if current is not None:
                    flush(current, bars, turn)
                current, bars, turn = sym, [], []
            bars.append(Bar(d, close, prev))
            turn.append((d, tv))
        if current is not None:
            flush(current, bars, turn)
    return symbols, np.column_stack(prices), np.column_stack(turnover)


def _month_ends(days: list[date], first: int, last: int) -> list[int]:
    return [
        t
        for t in range(first, last + 1)
        if t + 1 >= len(days) or days[t + 1].month != days[t].month
    ]


def run(universe: int = UNIVERSE) -> dict:
    with session() as s:
        cal = [
            r[0]
            for r in s.execute(
                text("select distinct date from daily_bar where symbol = :b order by date"),
                {"b": BENCHMARK},
            )
        ]
    T = len(cal)
    cal_index = {d: i for i, d in enumerate(cal)}
    symbols, P, TV = _load(cal_index, T)
    bench_col = symbols.index(BENCHMARK)
    bench = P[:, bench_col]
    log.info("replay: %d symbols on %d sessions", len(symbols), T)

    # forward-filled to the end, for outcomes: a delisted stock keeps its last close
    Pf = P.copy()
    for j in range(Pf.shape[1]):
        idx = np.flatnonzero(~np.isnan(Pf[:, j]))
        if idx.size:
            Pf[idx[-1] :, j] = Pf[idx[-1], j]

    history = np.cumsum(~np.isnan(P), axis=0)
    dates = _month_ends(cal, MIN_HISTORY + 10, T - 1 - min(WINDOWS))
    rules = list(CAUTION) + list(GOOD)
    cases: dict[str, list] = {k: [] for k in ("month", "late", *rules)}
    for w in WINDOWS:
        cases[f"ex{w}"] = []
        cases[f"fall{w}"] = []

    for n_month, t in enumerate(dates):
        lo = max(0, t - TURNOVER_WINDOW + 1)
        alive = (history[t] >= MIN_HISTORY) & ~np.isnan(P[t])
        alive[bench_col] = False
        med = np.where(alive, np.median(TV[lo : t + 1], axis=0), -1)
        chosen = np.argsort(-med)[:universe]
        chosen = chosen[med[chosen] > 0]
        v0 = max(0, t - VIEW + 1)
        bview = _view(cal[v0 : t + 1], bench[v0 : t + 1])
        e = t + 1
        for j in chosen:
            facts = HoldingFacts(
                series=_view(cal[v0 : t + 1], P[v0 : t + 1, j]), today=cal[t], bench=bview
            )
            codes = {o.code for o in check(facts)}
            cases["month"].append(n_month)
            cases["late"].append(cal[t] >= SPLIT)
            for r in rules:
                cases[r].append(r in codes)
            for w in WINDOWS:
                if e + w < T:
                    ret = Pf[e + w, j] / Pf[e, j] - 1
                    bret = bench[e + w] / bench[e] - 1
                    path = Pf[e : e + w + 1, j] / Pf[e, j] - 1
                    cases[f"ex{w}"].append((ret - bret) * 100)
                    cases[f"fall{w}"].append(float(np.nanmin(path)) * 100 <= -FALL_PCT)
                else:
                    cases[f"ex{w}"].append(np.nan)
                    cases[f"fall{w}"].append(False)

    arr = {k: np.array(v) for k, v in cases.items()}
    rng = np.random.default_rng(SEED)
    results = []
    periods = {
        "all": np.ones(arr["month"].size, bool),
        "2020-23": ~arr["late"],
        "2024-26": arr["late"],
    }
    for rule in rules:
        tone = "caution" if rule in CAUTION else "good"
        label = CAUTION.get(rule) or GOOD[rule]
        for w in WINDOWS:
            ex = arr[f"ex{w}"]
            measured = ~np.isnan(ex)
            outcomes = (
                {"trailed": ex <= -TRAIL_POINTS, "fell": arr[f"fall{w}"]}
                if tone == "caution"
                else {"beat": ex >= TRAIL_POINTS}
            )
            for outcome, hit in outcomes.items():
                for period, mask in periods.items():
                    m = measured & mask
                    rec = score(arr["month"][m], arr[rule][m], hit[m], ex[m], rng)
                    results.append(
                        {
                            "rule": rule,
                            "label": label,
                            "tone": tone,
                            "window": w,
                            "outcome": outcome,
                            "period": period,
                        }
                        | {
                            k: (round(v, 4) if isinstance(v, float) else v)
                            for k, v in rec.__dict__.items()
                        }
                    )

    try:
        version = (
            subprocess.run(
                ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=False
            ).stdout.strip()
            or None
        )
    except OSError:
        version = None
    params = {
        "from": cal[dates[0]].isoformat(),
        "to": cal[dates[-1]].isoformat(),
        "months": len(dates),
        "universe": universe,
        "cases": int(arr["month"].size),
        "windows": list(WINDOWS),
        "trail_points": TRAIL_POINTS,
        "fall_pct": FALL_PCT,
        "split": SPLIT.isoformat(),
        "benchmark": BENCHMARK,
        "symbols": len(symbols),
    }
    with session() as s:
        s.add(
            ReplayRun(
                ran_at=datetime.now(UTC), code_version=version, params=params, results=results
            )
        )
    return {k: params[k] for k in ("from", "to", "months", "cases")} | {"rows": len(results)}
