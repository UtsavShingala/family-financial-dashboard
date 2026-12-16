import numpy as np
import pytest

from financial_dashboard.portfolio.beside import compound, mixed, on_bad_days, weekly_correlation


def test_blocks_compound_and_the_short_first_one_is_dropped():
    r = np.array([0.5, *([0.01] * 10)])
    assert compound(r) == pytest.approx([1.01**5 - 1] * 2)


def test_opposite_things_steady_each_other():
    rng = np.random.default_rng(4)
    a = rng.normal(0, 0.01, 1000)
    assert weekly_correlation(a, a) == pytest.approx(1.0)
    assert weekly_correlation(a, -a) < -0.99
    half = mixed(a, -a, 0.5)
    assert half.vol_pct == pytest.approx(0.0, abs=1e-6) and half.worst_pct == pytest.approx(
        0.0, abs=1e-6
    )
    none = mixed(a, -a, 0.0)
    assert none.vol_pct > 10 and none.worst_pct < 0


def test_bad_days_are_the_holdings_own():
    mine = np.array([0.01] * 95 + [-0.05] * 5)
    other = np.array([-0.02] * 95 + [0.03, 0.03, 0.03, 0.03, -0.02])
    b = on_bad_days(mine, other)
    assert b.days == 5 and b.mine_pct == pytest.approx(-5) and b.other_up == pytest.approx(0.8)
