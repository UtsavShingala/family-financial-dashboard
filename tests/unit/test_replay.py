from datetime import date, timedelta

import numpy as np

from financial_dashboard.jobs.replay import _month_ends, _view
from financial_dashboard.portfolio.health import HoldingFacts, check


def test_month_ends_are_the_last_session_of_each_month():
    days = [
        date(2024, 1, 29) + timedelta(days=i)
        for i in range(40)
        if (date(2024, 1, 29) + timedelta(days=i)).weekday() < 5
    ]
    ends = _month_ends(days, 0, len(days) - 1)
    assert [days[t] for t in ends] == [date(2024, 1, 31), date(2024, 2, 29), days[-1]]


def test_the_rules_see_nothing_after_the_test_day():
    # a price that collapses the day after t must not change what the rules say at t
    days = [date(2023, 1, 2) + timedelta(days=i) for i in range(400)]
    prices = np.linspace(100, 200, 400)
    t = 300
    at_t = {
        o.code
        for o in check(HoldingFacts(series=_view(days[: t + 1], prices[: t + 1]), today=days[t]))
    }
    crashed = prices.copy()
    crashed[t + 1 :] = 10.0
    again = {
        o.code
        for o in check(HoldingFacts(series=_view(days[: t + 1], crashed[: t + 1]), today=days[t]))
    }
    assert at_t == again
    assert "above_long_avg" in at_t  # a steady rise is above its 200-day average


def test_a_view_skips_days_before_listing():
    days = [date(2024, 1, 1) + timedelta(days=i) for i in range(5)]
    s = _view(days, np.array([np.nan, np.nan, 10.0, 11.0, 12.0]))
    assert s.days == days[2:] and s.values == [10.0, 11.0, 12.0]
