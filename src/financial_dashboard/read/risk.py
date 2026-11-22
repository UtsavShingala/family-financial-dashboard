"""Risk and the one-year outlook for the family's holdings, assembled for the API.

The maths is in portfolio/risk.py and portfolio/simulate.py; this module loads today's holdings
and their price history and turns index numbers back into dates and names. The calendar is the
index fund's (it trades every session) and runs from the first stored price, so the window grows
by itself when older prices are loaded.

Results are cached on (owner, holdings, last price day): they change only when one of those does,
and the outlook takes a few seconds.
"""

import hashlib
from dataclasses import dataclass
from datetime import date

import numpy as np
from sqlalchemy import select

from financial_dashboard.db.models import Holding, Instrument
from financial_dashboard.db.session import session
from financial_dashboard.portfolio import garch
from financial_dashboard.portfolio import risk as rk
from financial_dashboard.portfolio import simulate as sim
from financial_dashboard.read.events import display_symbol
from financial_dashboard.read.portfolio import BENCHMARK_NAME, benchmark_series, book, series_for

# Named episodes for the stress replay. Each is used only once the price history reaches back
# to it, so these appear by themselves after a longer backfill.
EPISODES = (
    ("COVID crash", date(2020, 2, 19), date(2020, 3, 23)),
    ("2022 fall", date(2022, 1, 17), date(2022, 6, 17)),
    ("Smallcap slide", date(2024, 9, 26), date(2025, 3, 4)),
)
# The worst stretches of the market on record, whatever the history covers.
WORST_RUNS = ((20, "Worst month on record"), (60, "Worst three months on record"))
SENSITIVITY_PATHS = 2_000

_cache: dict[tuple, dict] = {}


@dataclass
class Basket:
    """Today's holdings and their prices on one calendar. Columns are companies."""

    owner: str | None
    days: list[date]
    prices: np.ndarray  # T x N, adjusted closes, NaN before listing
    returns: np.ndarray  # (T-1) x N
    bench_prices: np.ndarray  # T
    market: np.ndarray  # T-1, the index fund's daily returns
    isins: list[str]
    symbols: list[str]
    names: list[str]
    qty: np.ndarray
    values: np.ndarray  # rupees at the last close, NaN where there is no price
    key: tuple


def _load(owner: str | None) -> Basket | None:
    with session() as s:
        b = book(s, owner)
        by_isin: dict[str, tuple[Instrument, float]] = {}
        for lot in b.open_lots:  # what is still held after sales
            inst, q = by_isin.get(lot.isin, (b.instruments[lot.isin], 0.0))
            by_isin[lot.isin] = (inst, q + lot.qty)
        series = {isin: series_for(s, i) for isin, (i, _) in by_isin.items()}
        bench = benchmark_series(s)
    if not by_isin or not bench:
        return None

    isins = sorted(by_isin, key=lambda k: display_symbol(by_isin[k][0]))
    days = bench.days
    prices = rk.price_matrix(days, [series[k] for k in isins])
    bench_prices = np.array(bench.values)
    qty = np.array([by_isin[k][1] for k in isins])
    fingerprint = hashlib.sha1(
        repr([(k, round(by_isin[k][1], 4)) for k in isins]).encode()
    ).hexdigest()[:12]
    return Basket(
        owner=owner,
        days=days,
        prices=prices,
        returns=rk.simple_returns(prices),
        bench_prices=bench_prices,
        market=bench_prices[1:] / bench_prices[:-1] - 1.0,
        isins=isins,
        symbols=[display_symbol(by_isin[k][0]) for k in isins],
        names=[by_isin[k][0].name for k in isins],
        qty=qty,
        values=qty * prices[-1],
        key=(owner, fingerprint, days[-1], len(days)),
    )


def _cached(kind: str, owner: str | None, build) -> dict:
    basket = _load(owner)
    if basket is None:
        return {"owner": owner, "empty": True}
    key = (kind, *basket.key)
    if key not in _cache:
        if len(_cache) > 16:
            _cache.clear()
        _cache[key] = build(basket)
    return _cache[key]


def _seed(b: Basket) -> int:
    # fixed per last price day, so a reload shows the same numbers
    return int(b.days[-1].strftime("%Y%m%d"))


def _usable(b: Basket, left_out: list[int]) -> list[int]:
    out = set(left_out)
    return [j for j in range(len(b.isins)) if j not in out and not np.isnan(b.values[j])]


def _shut_out(b: Basket, left_out: list[int]) -> tuple[list[dict], list[dict]]:
    """Holdings the shared measures could not use: too young, or no price at all."""
    young = [
        {
            "symbol": b.symbols[j],
            "sessions": int((~np.isnan(b.prices[:, j])).sum()),
            "value": None if np.isnan(b.values[j]) else round(float(b.values[j]), 2),
        }
        for j in left_out
        if not np.isnan(b.values[j])
    ]
    unpriced = [{"symbol": b.symbols[j]} for j in range(len(b.isins)) if np.isnan(b.values[j])]
    return young, unpriced


def _dd_dict(d: rk.Drawdown | None, days: list[date]) -> dict | None:
    if d is None:
        return None
    return {
        "worst_pct": d.worst_pct,
        "peak": days[d.peak].isoformat(),
        "trough": days[d.trough].isoformat(),
        "recovered": days[d.recovered].isoformat() if d.recovered is not None else None,
        "sessions_to_recover": d.recovered - d.trough if d.recovered is not None else None,
        "sessions_since_trough": len(days) - 1 - d.trough,
        "current_pct": d.current_pct,
        "high": days[d.high].isoformat(),
    }


def _build_risk(b: Basket) -> dict:
    rng = np.random.default_rng(_seed(b))
    noisy, _, left_out = rk.fill_before_listing(b.returns, b.market, rng=rng)
    plain, filled, _ = rk.fill_before_listing(b.returns, b.market)
    use = _usable(b, left_out)
    young, unpriced = _shut_out(b, left_out)
    if len(use) < 2:
        return {"owner": b.owner, "empty": True, "left_out": young, "unpriced": unpriced}

    value = float(b.values[use].sum())
    w = b.values[use] / value
    cov = np.cov(noisy[:, use], rowvar=False) * rk.TRADING_DAYS
    corr = rk.correlation(cov)
    shares = rk.risk_shares(w, cov)
    bad = b.market <= np.quantile(b.market, rk.BAD_DAY_SHARE)
    cov_bad = np.cov(noisy[bad][:, use], rowvar=False)

    # today's basket, held all along: the backcast the page labels as such
    backcast = rk.backcast_prices(plain[:, use], b.prices[-1, use])
    basket_value = backcast @ b.qty[use]
    weekly = rk.weekly_log_returns(b.days, b.prices)
    weekly_bench = rk.weekly_log_returns(b.days, b.bench_prices[:, None])[:, 0]
    weekly_basket = rk.weekly_log_returns(b.days, basket_value[:, None])[:, 0]
    port_beta = rk.beta(weekly_basket, weekly_bench)
    port_dd = rk.drawdown(basket_value)
    bench_dd = rk.drawdown(b.bench_prices)
    under_p = rk.underwater(basket_value)
    under_b = rk.underwater(b.bench_prices)

    holdings = []
    for n, j in enumerate(use):
        own = ~np.isnan(b.prices[:, j])
        first = int(np.argmax(own))
        fit = rk.beta(weekly[:, j], weekly_bench)
        show_beta = fit is not None and fit[2] >= rk.BETA_MIN_WEEKS and fit[1] >= rk.BETA_MIN_R2
        holdings.append(
            {
                "isin": b.isins[j],
                "symbol": b.symbols[j],
                "name": b.names[j],
                "value": round(float(b.values[j]), 2),
                "weight_pct": round(float(w[n]) * 100, 2),
                "risk_share_pct": round(float(shares[n]) * 100, 2),
                "vol_pct": rk.annual_vol_pct(b.returns[:, j]),
                "beta": fit[0] if show_beta else None,
                "beta_r2": fit[1] if fit else None,
                "beta_weeks": fit[2] if fit else 0,
                "beta_hidden": None
                if show_beta
                else (
                    "under a year of weekly prices"
                    if fit is None or fit[2] < rk.BETA_MIN_WEEKS
                    else "moves too loosely with the market to say"
                ),
                "from": b.days[first].isoformat(),
                "sessions": int(own.sum()),
                "volatility": garch.as_dict(garch.from_prices(b.prices[:, j])),
                "filled": j in filled,
                "drawdown": _dd_dict(rk.drawdown(b.prices[first:, j]), b.days[first:]),
                "moves_with": [b.symbols[use[k]] for k in rk.top_partners(corr, n)],
            }
        )
    holdings.sort(key=lambda h: -h["risk_share_pct"])

    group_list = []
    for g in rk.groups(corr):
        members = [use[k] for k in g]
        sub = corr[np.ix_(g, g)]
        group_list.append(
            {
                "symbols": sorted(b.symbols[j] for j in members),
                "money_pct": round(float(w[g].sum()) * 100, 2),
                "risk_pct": round(float(shares[g].sum()) * 100, 2),
                "avg_corr": round(rk.average_correlation(sub), 2),
            }
        )
    avg = rk.average_correlation(corr)
    return {
        "owner": b.owner,
        "empty": False,
        "benchmark": BENCHMARK_NAME,
        "from": b.days[0].isoformat(),
        "to": b.days[-1].isoformat(),
        "sessions": len(b.days),
        "portfolio": {
            "value": round(value, 2),
            "holdings": len(use),
            "vol_pct": rk.annual_vol_pct(np.diff(basket_value) / basket_value[:-1]),
            "bench_vol_pct": rk.annual_vol_pct(b.market),
            "beta": port_beta[0] if port_beta else None,
            "beta_r2": port_beta[1] if port_beta else None,
            "beta_weeks": port_beta[2] if port_beta else 0,
            "drawdown": _dd_dict(port_dd, b.days),
            "bench_drawdown": _dd_dict(bench_dd, b.days),
            "underwater": [
                {
                    "date": d.isoformat(),
                    "portfolio": round(float(p), 2),
                    "bench": round(float(q), 2),
                }
                for d, p, q in zip(b.days, under_p, under_b, strict=True)
            ],
        },
        "together": {
            "bets": round(rk.independent_bets(w, cov), 1),
            "bets_bad_days": round(rk.independent_bets(w, cov_bad), 1),
            "bad_days": int(bad.sum()),
            "money_spread": round(rk.money_spread(w), 1),
            "avg_corr": round(avg, 2),
            "ceiling": round(1 / avg, 1) if avg > 0 else None,
            "groups": group_list,
            "group_min_corr": rk.GROUP_MIN_CORR,
        },
        "holdings": holdings,
        "filled": [b.symbols[j] for j in filled if j in use],
        "left_out": young,
        "unpriced": unpriced,
        "mood": rk.mood(b.bench_prices),
    }


def owners() -> list[str]:
    with session() as s:
        return sorted(o for o in s.scalars(select(Holding.owner).distinct()) if o)


def risk(owner: str | None = None) -> dict:
    return _cached("risk", owner, _build_risk) | {"owners": owners()}


def _rows_between(days: list[date], start: date, end: date) -> tuple[int, int] | None:
    """First and last return rows covering the close of `start` to the close of `end`, if the
    history reaches back. Row t is the move from days[t] to days[t + 1]."""
    if days[0] > start or days[-1] < end:
        return None
    first = next(t for t, d in enumerate(days) if d >= start)
    last_day = max(t for t, d in enumerate(days) if d <= end)
    return (first, last_day - 1) if last_day - 1 >= first else None


def _build_outlook(b: Basket) -> dict:
    rng = np.random.default_rng(_seed(b))
    noisy, filled, left_out = rk.fill_before_listing(b.returns, b.market, rng=rng)
    plain, _, _ = rk.fill_before_listing(b.returns, b.market)
    use = _usable(b, left_out)
    young, unpriced = _shut_out(b, left_out)
    if not use:
        return {"owner": b.owner, "empty": True, "left_out": young, "unpriced": unpriced}
    values0 = b.values[use]
    total = float(values0.sum())
    both = sim.remove_drift(np.column_stack([noisy[:, use], b.market]))
    rows = both.shape[0]

    idx = sim.stationary_indices(rows, sim.PATHS, sim.HORIZON, sim.MEAN_BLOCK, rng)
    mine = sim.centred(both[:, :-1], values0, idx)
    fund = sim.centred(both[:, -1:], np.array([total]), idx)
    fan = sim.fan_points(mine)
    for point, f in zip(fan, sim.fan_points(fund), strict=True):
        point["bench_p50"] = f["p50"]
        point["bench_p05"] = f["p05"]

    # how much the answer leans on the choices made: run length, and removing the drift
    def p05(block: float) -> float:
        i = sim.stationary_indices(rows, SENSITIVITY_PATHS, sim.HORIZON, block, rng)
        return round(float(np.percentile(sim.centred(both[:, :-1], values0, i).end, 5)), 2)

    i = sim.stationary_indices(rows, SENSITIVITY_PATHS, sim.HORIZON, sim.MEAN_BLOCK, rng)
    drift_end = sim.simulate(noisy[:, use], values0, i).end

    stress = []
    plain_use = plain[:, use]
    pending = []
    for name, start, end in EPISODES:
        span = _rows_between(b.days, start, end)
        if span:
            stress.append(_stress(name, "named", span, plain_use, values0, b))
        else:
            pending.append(name)
    for length, name in WORST_RUNS:
        span = _worst_rows(b.market, length)
        if span:
            stress.append(_stress(name, "worst", span, plain_use, values0, b))

    return {
        "owner": b.owner,
        "empty": False,
        "benchmark": BENCHMARK_NAME,
        "window_from": b.days[0].isoformat(),
        "window_to": b.days[-1].isoformat(),
        "window_sessions": len(b.days),
        "horizon_sessions": sim.HORIZON,
        "paths": sim.PATHS,
        "mean_block": sim.MEAN_BLOCK,
        "mine": sim.summarise(mine, total),
        "fund": sim.summarise(fund, total),
        "fan": fan,
        "stress": stress,
        "stress_pending": pending,  # named episodes the price history does not reach yet
        "filled": [b.symbols[j] for j in filled if j in use],
        "left_out": young,
        "unpriced": unpriced,
        "checks": {
            "p05_block_1": p05(1),
            "p05_block_10": p05(10),
            "p05_block_40": p05(40),
            "with_drift_p05": round(float(np.percentile(drift_end, 5)), 2),
            "with_drift_p50": round(float(np.percentile(drift_end, 50)), 2),
            "with_drift_p95": round(float(np.percentile(drift_end, 95)), 2),
        },
    }


def _worst_rows(market: np.ndarray, length: int) -> tuple[int, int] | None:
    span = sim.worst_stretch(market, length)
    return (span[0], span[1] - 1) if span else None


def _stress(
    name: str, kind: str, span: tuple[int, int], r: np.ndarray, values0: np.ndarray, b: Basket
) -> dict:
    first, last = span
    mine = sim.replay(r, values0, first, last + 1)
    fund = sim.replay(b.market[:, None], np.array([values0.sum()]), first, last + 1)
    return {
        "name": name,
        "kind": kind,
        "from": b.days[first].isoformat(),  # the close before the first move
        "to": b.days[last + 1].isoformat(),
        "sessions": last + 1 - first,
        "mine": mine | {"worst_at": b.days[mine["worst_at"] + 1].isoformat()},
        "fund": fund | {"worst_at": b.days[fund["worst_at"] + 1].isoformat()},
    }


def outlook(owner: str | None = None) -> dict:
    return _cached("outlook", owner, _build_outlook) | {"owners": owners()}


def market_mood() -> dict | None:
    with session() as s:
        bench = benchmark_series(s)
    if not bench:
        return None
    out = rk.mood(np.array(bench.values))
    return out | {"as_of": bench.days[-1].isoformat(), "benchmark": BENCHMARK_NAME} if out else None
