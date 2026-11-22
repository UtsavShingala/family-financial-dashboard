import numpy as np
import pytest

from financial_dashboard.measure.track_record import score, wilson


def test_wilson_against_known_values():
    lo, hi = wilson(8, 10)
    assert lo == pytest.approx(0.49, abs=0.01) and hi == pytest.approx(0.94, abs=0.01)
    assert wilson(0, 0) == (0.0, 1.0)


def _cases(months=24, per=40, seed=0, signal=0.0):
    rng = np.random.default_rng(seed)
    month = np.repeat(np.arange(months), per)
    flagged = rng.random(month.size) < 0.2
    p = 0.35 + signal * flagged  # a real rule raises the chance of a hit when it fires
    hit = rng.random(month.size) < p
    excess = np.where(hit, -8.0, 2.0)
    return month, flagged, hit, excess


def test_a_rule_with_no_skill_rarely_beats_random():
    # at the 95th percentile a skill-less rule still "wins" about 1 time in 20, by chance
    wins = 0
    for seed in range(20):
        r = score(
            *_cases(seed=seed), rng=np.random.default_rng(100 + seed), shuffles=200, boots=100
        )
        wins += bool(r.beats_random)
    assert wins <= 4
    r = score(*_cases(seed=7), rng=np.random.default_rng(1), shuffles=200, boots=200)
    assert r.low <= r.base_rate <= r.high  # its range includes the base rate


def test_a_rule_with_skill_beats_random_and_the_base_rate():
    r = score(*_cases(signal=0.25), rng=np.random.default_rng(2), shuffles=300, boots=300)
    assert r.beats_random and r.lift > 1.3
    assert r.low > r.base_rate


def test_too_few_cases_say_so():
    month, flagged, hit, excess = _cases(months=5, per=10)
    r = score(month, flagged, hit, excess, rng=np.random.default_rng(3), shuffles=50, boots=50)
    assert not r.enough


def test_the_shuffle_keeps_each_months_count():
    # a month with every stock flagged has nothing to shuffle: the shuffled rate equals the real one
    month = np.zeros(10, dtype=int)
    flagged = np.ones(10, dtype=bool)
    hit = np.array([1, 1, 1, 0, 0, 0, 0, 0, 0, 0], dtype=bool)
    r = score(
        month, flagged, hit, np.zeros(10), rng=np.random.default_rng(4), shuffles=50, boots=50
    )
    assert r.shuffle_p95 == pytest.approx(0.3) and not r.beats_random
