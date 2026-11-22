import math

import numpy as np
import pytest

from financial_dashboard.portfolio.garch import describe, fit


def simulate(n, w, alpha, beta, seed):
    rng = np.random.default_rng(seed)
    r = np.empty(n)
    s2 = w / (1 - alpha - beta)
    for t in range(n):
        r[t] = math.sqrt(s2) * rng.standard_normal()
        s2 = w + alpha * r[t] ** 2 + beta * s2
    return r


def test_recovers_known_parameters():
    r = simulate(1000, w=0.05, alpha=0.10, beta=0.85, seed=1)  # long-run variance 1.0
    f = fit(r)
    assert f.alpha == pytest.approx(0.10, abs=0.05)
    assert f.beta == pytest.approx(0.85, abs=0.08)
    assert f.long_run_pct == pytest.approx(1.0, abs=0.15)
    assert f.half_life_days > 3


def test_a_big_last_day_after_calm_is_many_sigma():
    r = simulate(800, w=0.02, alpha=0.08, beta=0.90, seed=2)
    r = np.append(r[:-1], -6.0)
    f = fit(r)
    assert f.today_sigma < -3 and describe(f.today_sigma) == "very unusual"
    assert f.now_pct > f.long_run_pct  # a shock raises the expected swing for tomorrow


def test_too_little_history_gives_no_fit():
    assert fit(np.random.default_rng(3).standard_normal(100)) is None


def test_same_returns_same_fit():
    r = simulate(600, w=0.05, alpha=0.1, beta=0.85, seed=4)
    assert fit(r) == fit(r.copy())


def test_words():
    assert describe(0.4) == "a quiet day"
    assert describe(-1.5) == "a normal-sized move"
    assert describe(2.2) == "unusual"
