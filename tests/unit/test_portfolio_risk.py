from datetime import date, timedelta

import numpy as np
import pytest

from financial_dashboard.portfolio import risk as rk
from financial_dashboard.portfolio.performance import Bar, Series


def test_drawdown_of_a_known_path():
    d = rk.drawdown(np.array([100.0, 120.0, 90.0, 130.0]))
    assert d.worst_pct == -25.0
    assert (d.peak, d.trough, d.recovered) == (1, 2, 3)
    assert d.current_pct == 0.0 and d.high == 3


def test_drawdown_not_yet_recovered():
    d = rk.drawdown(np.array([100.0, 80.0, 90.0]))
    assert d.worst_pct == -20.0 and d.recovered is None
    assert d.current_pct == -10.0


def test_a_rising_line_never_falls():
    d = rk.drawdown(np.array([1.0, 2.0, 3.0]))
    assert d.worst_pct == 0.0 and d.recovered is None


def test_identical_holdings_are_one_bet():
    rng = np.random.default_rng(0)
    r = rng.normal(0, 0.01, 500)
    cov = np.cov(np.column_stack([r, r, r]), rowvar=False)
    w = np.full(3, 1 / 3)
    assert rk.independent_bets(w, cov) == pytest.approx(1.0, abs=1e-9)
    assert rk.money_spread(w) == pytest.approx(3.0)


def test_unrelated_equal_holdings_are_n_bets():
    rng = np.random.default_rng(1)
    r = rng.normal(0, 0.01, (20_000, 8))
    cov = np.cov(r, rowvar=False)
    assert rk.independent_bets(np.full(8, 1 / 8), cov) == pytest.approx(8.0, rel=0.03)


def test_common_correlation_caps_the_bets():
    # N / (1 + (N - 1) rho), which can never pass 1 / rho
    n, rho = 50, 0.25
    cov = np.full((n, n), rho) + np.eye(n) * (1 - rho)
    bets = rk.independent_bets(np.full(n, 1 / n), cov)
    assert bets == pytest.approx(n / (1 + (n - 1) * rho))
    assert bets < 1 / rho


def test_risk_shares_sum_to_one_and_follow_volatility():
    cov = np.diag([0.04, 0.01])  # the first holding swings twice as much
    shares = rk.risk_shares(np.array([0.5, 0.5]), cov)
    assert shares.sum() == pytest.approx(1.0)
    assert shares[0] == pytest.approx(0.8)


def test_groups_join_what_moves_together():
    corr = np.array(
        [
            [1.0, 0.8, 0.7, 0.1],
            [0.8, 1.0, 0.75, 0.0],
            [0.7, 0.75, 1.0, 0.1],
            [0.1, 0.0, 0.1, 1.0],
        ]
    )
    assert rk.groups(corr, 0.5) == [[0, 1, 2]]
    assert rk.top_partners(corr, 0, k=2) == [1, 2]
    assert rk.top_partners(corr, 3) == []  # moves with nothing


def test_beta_recovers_a_known_slope():
    rng = np.random.default_rng(2)
    m = rng.normal(0, 0.02, 300)
    s = 1.5 * m + rng.normal(0, 0.005, 300)
    b, r2, n = rk.beta(s, m)
    assert b == pytest.approx(1.5, abs=0.05) and r2 > 0.9 and n == 300


def test_weekly_returns_use_the_last_close_of_each_week():
    days = [date(2026, 11, 2) + timedelta(days=i) for i in range(12) if (i % 7) < 5]
    prices = np.arange(1.0, len(days) + 1)[:, None]  # Mon 2 Nov .. Fri 13 Nov
    weekly = rk.weekly_log_returns(days, prices)
    assert weekly.shape == (1, 1)
    assert weekly[0, 0] == pytest.approx(np.log(10 / 5))  # Fri 13 Nov close over Fri 6 Nov close


def test_price_matrix_carries_a_missing_day_and_leaves_the_past_empty():
    d = [date(2026, 1, k) for k in (5, 6, 7)]
    late = Series([Bar(d[1], 10.0, 10.0), Bar(d[2], 11.0, 10.0)])
    gap = Series([Bar(d[0], 5.0, 5.0), Bar(d[2], 6.0, 5.0)])
    p = rk.price_matrix(d, [late, gap])
    assert np.isnan(p[0, 0]) and p[1, 0] == 10.0
    assert p[1, 1] == 5.0  # did not trade: last price carried


def test_fill_before_listing_follows_the_market_and_leaves_out_the_very_young():
    rng = np.random.default_rng(3)
    market = rng.normal(0, 0.01, 200)
    young = 2.0 * market + rng.normal(0, 0.001, 200)
    young[:100] = np.nan
    too_young = np.full(200, np.nan)
    too_young[-10:] = 0.01
    r = np.column_stack([young, too_young])
    out, filled, left_out = rk.fill_before_listing(r, market)
    assert filled == [0] and left_out == [1]
    assert out[:100, 0] == pytest.approx(2.0 * market[:100], abs=0.002)
    assert not np.isnan(out[:, 0]).any()


def test_backcast_ends_at_today_and_replays_the_moves():
    r = np.array([[0.10], [-0.50]])
    p = rk.backcast_prices(r, np.array([55.0]))
    assert p[:, 0] == pytest.approx([100.0, 110.0, 55.0])


def test_mood_needs_history_and_names_a_stormy_spell():
    assert rk.mood(np.linspace(100, 110, 50)) is None
    rng = np.random.default_rng(4)
    calm = rng.normal(0, 0.003, 200)
    storm = rng.normal(0, 0.03, 20)
    values = 100 * np.cumprod(1 + np.concatenate([calm, storm]))
    m = rk.mood(values)
    assert m["label"] == "stormy" and m["percentile"] >= 95
