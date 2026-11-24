from datetime import date, datetime, timedelta

import pytest

from financial_dashboard.core.time import IST
from financial_dashboard.read.ahead import estimated_results, next_quarter_end
from financial_dashboard.research.event_study import (
    action_kind,
    dividend_amount,
    likely_range,
    quantile,
    reactions,
    same_quarter,
    summarise,
)


def _calendar(n: int, start=date(2025, 1, 1)) -> list[date]:
    days, d = [], start
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    return days


def test_reaction_is_measured_against_the_market_on_the_reaction_day():
    days = _calendar(100)
    # a stock that alternates +1% / -1% (a normal swing of about 1%) and a flat-then-up market
    stock, market = [100.0], [100.0]
    for k in range(1, 100):
        stock.append(stock[-1] * (1.01 if k % 2 else 0.99))
        market.append(market[-1])
    i = 80
    stock[i:] = [x * 1.05 for x in stock[i:]]  # +5% on day 80 on top of its swing
    market[i:] = [x * 1.01 for x in market[i:]]  # the market +1% that day
    after_close = datetime.combine(days[i - 1], datetime.min.time(), IST).replace(hour=19)
    (r,) = reactions([after_close], days, stock, market)
    assert r.day == days[i]
    assert r.market_pct == pytest.approx(1.0, abs=0.01)
    expected = (stock[i] / stock[i - 1] - 1) * 100 - 1.0
    assert r.excess_pct == pytest.approx(expected, abs=0.01)
    assert r.normal_pct == pytest.approx(1.0, abs=0.05)
    assert r.z == pytest.approx(r.excess_pct / r.normal_pct, abs=0.02)


def test_filed_in_market_hours_reacts_the_same_day_and_revisions_count_once():
    days = _calendar(30)
    stock = [100.0 + k for k in range(30)]
    market = [100.0] * 30
    noon = datetime.combine(days[10], datetime.min.time(), IST).replace(hour=12)
    later = noon.replace(hour=14)
    rs = reactions([noon, later], days, stock, market)
    assert [r.day for r in rs] == [days[10]]


def test_missing_prices_skip_the_event():
    days = _calendar(30)
    stock: list[float | None] = [100.0] * 30
    stock[10] = None
    t = datetime.combine(days[10], datetime.min.time(), IST).replace(hour=10)
    assert reactions([t], days, stock, [100.0] * 30) == []


def test_summary_and_the_scaled_range():
    days = _calendar(400)
    stock = [100.0 * (1.01 if k % 2 else 1.0) for k in range(400)]  # a 1% swing every day
    market = [100.0] * 400
    events = []
    for n, i in enumerate(range(100, 380, 30)):
        bump = 1.04 if n % 2 else 0.97
        stock[i:] = [x * bump for x in stock[i:]]
        events.append(datetime.combine(days[i], datetime.min.time(), IST).replace(hour=10))
    rs = reactions(events, days, stock, market)
    sm = summarise(rs)
    assert sm.n == len(events) == 10
    assert 0 < sm.up < sm.n
    assert sm.low_pct < 0 < sm.high_pct
    lo, hi = likely_range(sm, normal_now_pct=2 * rs[0].normal_pct)
    # twice today's swing: about twice the past range
    assert lo == pytest.approx(2 * sm.z_low * rs[0].normal_pct, abs=0.2)
    assert hi > sm.high_pct
    few = summarise(rs[:3])
    assert few.low_pct is None and likely_range(few, 1.0) is None


def test_quantile_matches_numpy_linear():
    import numpy as np

    xs = [3.0, -1.0, 4.0, 1.0, 5.0, -9.0, 2.0, 6.0]
    for q in (0.1, 0.5, 0.9):
        assert quantile(xs, q) == pytest.approx(float(np.quantile(xs, q)))


def test_one_time_per_quarter():
    t0 = datetime(2024, 1, 11, 20, 39, tzinfo=IST)
    times = [t0 + timedelta(minutes=3), t0, t0 + timedelta(days=14), t0 + timedelta(days=91)]
    assert same_quarter(times) == [t0, t0 + timedelta(days=91)]


def test_dividend_amounts_and_kinds():
    assert dividend_amount("Interim Dividend - Rs 10.25 Per Share") == 10.25
    assert dividend_amount("Dividend - Re 0.50 Per Share") == 0.5
    assert (
        dividend_amount("Final Dividend - Rs 5 Per Share And Special Dividend - Rs 2 Per Share")
        == 7
    )
    assert dividend_amount("Bonus 1:1") is None
    assert (
        action_kind("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Re 1/-") == "split"
    )
    assert action_kind("Bonus 1:1") == "bonus"
    assert action_kind("Interest Payment") == "other"


def test_next_results_estimated_from_the_same_quarter_in_past_years():
    assert next_quarter_end(date(2026, 9, 30)) == date(2026, 12, 31)
    assert next_quarter_end(date(2026, 12, 31)) == date(2027, 3, 31)
    ends = [date(2024, 12, 31), date(2025, 9, 30), date(2025, 12, 31), date(2026, 9, 30)]
    times = [
        datetime(2025, 1, 9, 21, 0, tzinfo=IST),
        datetime(2025, 10, 9, 21, 0, tzinfo=IST),
        datetime(2026, 1, 12, 15, 50, tzinfo=IST),
        datetime(2026, 10, 8, 15, 40, tzinfo=IST),
    ]
    est = estimated_results(times, ends)
    assert est["quarter_end"] == "2026-12-31"
    assert est["earliest"] == "2027-01-09" and est["latest"] == "2027-01-12"
    assert est["years"] == 2
