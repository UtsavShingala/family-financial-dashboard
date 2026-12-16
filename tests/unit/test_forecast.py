"""The Forecast lab's arithmetic: above all, that no forecast ever sees the day it is for."""

import numpy as np
import pytest

from financial_dashboard.research import forecast as fc


def walk(n=900, seed=3):
    """A price with GARCH-like swings, and its daily spread."""
    rng = np.random.default_rng(seed)
    h, r = 1.0, np.zeros(n)
    for t in range(1, n):
        h = 0.05 + 0.10 * r[t - 1] ** 2 + 0.85 * h
        r[t] = np.sqrt(h) * rng.standard_normal()
    return fc.Asset("X", 100 * np.exp(np.cumsum(r) / 100), np.abs(r) / 100 + 0.005)


def test_folds_cover_every_day_once_after_the_first_training():
    got = list(fc.folds(1728))
    assert got[0] == (500, 625) and got[-1][1] == 1728
    assert all(a[1] == b[0] for a, b in zip(got, got[1:], strict=False))


@pytest.mark.parametrize("name", ["rolling", "ewma", "garch", "har", "moving"])
def test_no_forecast_sees_its_own_day_or_later(name):
    a = walk()
    make = {
        "rolling": lambda x: fc.rolling_variance(x.r),
        "ewma": lambda x: fc.ewma_variance(x.r),
        "garch": lambda x: fc.garch_variance(x.r, 1.0, 0.1, 0.85, 0.0),
        "har": lambda x: fc.har_variance(x.r, x.range_var, 500),
        "moving": lambda x: fc.moving_average_return(x.close),
    }[name]
    t = 700
    changed = fc.Asset("X", a.close.copy(), a.spread.copy())
    changed.close[t:] *= np.linspace(1.5, 3.0, changed.close.size - t)  # rewrite the future
    changed.spread[t:] *= 7
    assert np.allclose(make(a)[500 : t + 1], make(changed)[500 : t + 1])
    assert not np.allclose(make(a)[t + 1 : t + 40], make(changed)[t + 1 : t + 40])


def test_a_network_is_shown_only_days_before_and_scaled_by_the_past():
    x = np.arange(60, dtype=float)[:, None]
    w = fc.windows(x, np.array([30, 31]))
    assert w.shape == (2, fc.LOOKBACK, 1)
    assert w[0, -1, 0] == 29 and w[1, -1, 0] == 30  # the last thing seen is yesterday
    late = x.copy()
    late[40:] = 1e6
    assert np.allclose(fc.scale(x, 40)[:40], fc.scale(late, 40)[:40])


def test_the_loss_prefers_the_true_variance():
    rng = np.random.default_rng(0)
    r = 2.0 * rng.standard_normal(20_000)
    best = fc.qlike(np.full(r.size, 4.0), r).mean()
    assert best < fc.qlike(np.full(r.size, 2.5), r).mean()
    assert best < fc.qlike(np.full(r.size, 6.0), r).mean()
    assert fc.expected_size(np.array([4.0]))[0] == pytest.approx(np.abs(r).mean(), rel=0.02)


def test_diebold_mariano_finds_a_real_difference_and_not_a_lucky_one():
    rng = np.random.default_rng(5)
    base = rng.exponential(1, 1200)
    real = fc.diebold_mariano(base - 0.1 + rng.normal(0, 0.5, 1200), base)
    assert real.gain > 0 and real.p < 0.001
    lucky = [
        fc.diebold_mariano(rng.exponential(1, 400), rng.exponential(1, 400)).p for _ in range(400)
    ]
    assert 0.02 < np.mean(np.array(lucky) < 0.05) < 0.09  # about one in twenty, as it should be
    assert fc.diebold_mariano(base, base).p == 1.0


def test_the_verdict_needs_both_significance_and_most_series():
    good, weak, bad = fc.Test(0.1, 3.0, 0.003), fc.Test(0.1, 1.0, 0.3), fc.Test(-0.1, -3.0, 0.003)
    assert fc.verdict(good, 4, 5) == "better"
    assert fc.verdict(good, 3, 5) == "no real difference"
    assert fc.verdict(weak, 5, 5) == "no real difference"
    assert fc.verdict(bad, 0, 5) == "worse"


def test_direction_counts_only_days_with_a_direction():
    assert fc.hit_rate(np.array([1, -1, 0, 2.0]), np.array([2, 1, 5, 0.0])) == 0.5
    assert fc.hit_rate(np.zeros(3), np.ones(3)) is None


def test_the_networks_learn_a_pattern_and_repeat_exactly():
    pytest.importorskip("torch")
    from financial_dashboard.research import networks

    rng = np.random.default_rng(2)
    x = rng.normal(size=(500, fc.LOOKBACK, 1))
    y = 0.8 * x[:, -1, 0] + 0.1 * rng.normal(size=500)
    got = networks.fit_predict("gru", "price", x[:400], y[:400], x[400:], seeds=(1,))
    assert np.corrcoef(got, y[400:])[0, 1] > 0.9
    again = networks.fit_predict("gru", "price", x[:400], y[:400], x[400:], seeds=(1,))
    assert np.allclose(got, again)


def test_a_few_freak_ranges_do_not_shrink_every_har_forecast():
    a = walk()
    freak = fc.Asset("X", a.close, a.spread.copy())
    freak.spread[[100, 200, 300, 400]] = 0.5  # one bad trade a day: a 65% "range"
    clean, hurt = (fc.har_variance(x.r, x.range_var, 500)[500:] for x in (a, freak))
    assert 0.6 < np.median(hurt) / np.median(clean) < 1.6
