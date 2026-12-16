"""Gold next to the family's holdings, over the same past days (GOLDBEES, a gold fund on NSE)."""

from dataclasses import asdict

import numpy as np

from financial_dashboard.db.session import session
from financial_dashboard.portfolio import beside
from financial_dashboard.portfolio import risk as rk
from financial_dashboard.portfolio import simulate as sim
from financial_dashboard.read import risk
from financial_dashboard.read.portfolio import _cached_series, _series

SYMBOL, NAME = "GOLDBEES", "Gold (GOLDBEES, a gold fund on NSE)"
PARTS = (0.0, 0.1, 0.2)


def _build(b: risk.Basket) -> dict:
    with session() as s:
        gold = _cached_series(f"nse:{SYMBOL}", lambda: _series(s, SYMBOL))
    prices = rk.price_matrix(b.days, [gold])[:, 0]
    if np.isnan(prices).any():
        return {"owner": b.owner, "empty": True}
    g = prices[1:] / prices[:-1] - 1
    filled, _, left_out = rk.fill_before_listing(b.returns, b.market)
    use = risk._usable(b, left_out)
    if not use:
        return {"owner": b.owner, "empty": True}
    values = b.values[use]
    r = filled[:, use]
    mine = r @ (values / values.sum())  # today's split, held through every day

    episodes = []
    for name, start, end in risk.EPISODES:
        span = risk._rows_between(b.days, start, end)
        if span is None:
            continue
        first, last = span
        ends = {
            "mine": sim.replay(r, values, first, last + 1),
            "market": sim.replay(b.market[:, None], np.array([1.0]), first, last + 1),
            "gold": sim.replay(g[:, None], np.array([1.0]), first, last + 1),
        }
        episodes.append(
            {
                "name": name,
                "from": b.days[first].isoformat(),
                "to": b.days[last + 1].isoformat(),
                **{k: round(v["end_pct"], 1) for k, v in ends.items()},
            }
        )
    bad = beside.on_bad_days(mine, g)
    return {
        "owner": b.owner,
        "empty": False,
        "name": NAME,
        "from": b.days[0].isoformat(),
        "to": b.days[-1].isoformat(),
        "corr_mine": round(beside.weekly_correlation(mine, g), 2),
        "corr_market": round(beside.weekly_correlation(b.market, g), 2),
        "gold_vol_pct": round(rk.annual_vol_pct(g) or 0.0, 1),
        "bad_days": {k: round(v, 2) for k, v in asdict(bad).items()},
        "episodes": episodes,
        "mixes": [
            {k: round(v, 2) for k, v in asdict(beside.mixed(mine, g, part)).items()}
            for part in PARTS
        ],
    }


def beside_gold(owner: str | None = None) -> dict:
    return risk._cached("gold", owner, _build)
