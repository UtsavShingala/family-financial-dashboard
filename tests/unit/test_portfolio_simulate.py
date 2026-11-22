import numpy as np
import pytest

from financial_dashboard.portfolio import simulate as sim


def test_same_seed_same_paths():
    a = sim.stationary_indices(100, 50, 30, 5, np.random.default_rng(7))
    b = sim.stationary_indices(100, 50, 30, 5, np.random.default_rng(7))
    assert (a == b).all()


def test_every_index_is_a_real_day_and_runs_average_the_block():
    idx = sim.stationary_indices(300, 2000, 250, 20, np.random.default_rng(8))
    assert idx.min() >= 0 and idx.max() < 300
    # a run continues when the next index is the following day (with wrap-around)
    breaks = (idx[:, 1:] != (idx[:, :-1] + 1) % 300).mean()
    assert 1 / breaks == pytest.approx(20, rel=0.1)


def test_whole_days_are_resampled_together():
    # two columns that are exact opposites stay opposite on every simulated day
    r = np.linspace(-0.02, 0.02, 50)
    both = np.column_stack([r, -r])
    idx = sim.stationary_indices(50, 10, 20, 4, np.random.default_rng(9))
    picked = both[idx]
    assert (picked[..., 0] == -picked[..., 1]).all()


def test_no_movement_gives_one_value():
    s = sim.simulate(np.zeros((40, 2)), np.array([100.0, 50.0]), np.zeros((30, 25), dtype=np.int32))
    assert np.allclose(s.end, 150.0) and np.allclose(s.worst_fall_pct, 0.0)


def test_remove_drift_keeps_swings_and_drops_the_trend():
    rng = np.random.default_rng(10)
    r = rng.normal(0.002, 0.01, (500, 1))  # a steady riser
    flat = sim.remove_drift(r)
    assert np.log1p(flat).mean() == pytest.approx(0.0, abs=1e-12)
    assert np.log1p(flat).std() == pytest.approx(np.log1p(r).std())


def test_centred_puts_the_middle_year_at_today():
    rng = np.random.default_rng(11)
    r = sim.remove_drift(rng.normal(0.001, 0.02, (400, 5)))
    idx = sim.stationary_indices(400, 4000, 250, 20, rng)
    values0 = np.full(5, 200.0)
    s = sim.centred(r, values0, idx)
    assert np.median(s.end) == pytest.approx(1000.0, rel=1e-9)  # exact, not estimated


def test_summary_counts_and_orders():
    end = np.arange(1, 101, dtype=float)
    s = sim.Simulated(end=end, worst_fall_pct=-end / 10, fan=end[:, None], steps=[1])
    out = sim.summarise(s, value_now=50.5)
    assert out["end"]["p05"] < out["end"]["p50"] < out["end"]["p95"]
    assert out["down_years"] == 50
    assert out["worst5_avg"] == pytest.approx(3.0)  # mean of 1..5


def test_replay_and_worst_stretch():
    market = np.array([0.01, -0.10, -0.10, 0.05, 0.01])
    assert sim.worst_stretch(market, 2) == (1, 3)
    out = sim.replay(market[:, None], np.array([100.0]), 1, 4)
    assert out["worst_pct"] == pytest.approx(-19.0)
    assert out["end_pct"] == pytest.approx((0.9 * 0.9 * 1.05 - 1) * 100)
    assert out["worst_at"] == 2
