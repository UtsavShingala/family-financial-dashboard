import math

import pytest

from financial_dashboard.portfolio.options import bs_price, expected_move, mid, straddle_iv


def test_black_scholes_matches_a_textbook_value():
    # S=100, K=100, 1 year, sigma 20%, r=5%: call 10.45, put 5.57 (Hull)
    assert bs_price(100, 100, 1, 0.2, True, r=0.05) == pytest.approx(10.45, abs=0.01)
    assert bs_price(100, 100, 1, 0.2, False, r=0.05) == pytest.approx(5.57, abs=0.01)


def test_put_call_parity():
    c = bs_price(2376, 2400, 30 / 365, 0.25, True)
    p = bs_price(2376, 2400, 30 / 365, 0.25, False)
    assert c - p == pytest.approx(2376 - 2400 * math.exp(-0.065 * 30 / 365), abs=1e-6)


def test_implied_vol_round_trip():
    years = 21 / 365
    price = bs_price(1000, 1000, years, 0.32, True) + bs_price(1000, 1000, years, 0.32, False)
    assert straddle_iv(1000, 1000, years, price) == pytest.approx(0.32, abs=1e-6)
    assert straddle_iv(1000, 1000, years, 0) is None


def test_expected_move_and_the_results_day_part():
    years = 30 / 365
    sigma = 0.40  # an elevated implied vol, as before results
    c = bs_price(500, 500, years, sigma, True)
    p = bs_price(500, 500, years, sigma, False)
    m = expected_move(500, 500, c, p, 30, normal_daily_pct=1.5)
    assert m.iv_pct == pytest.approx(40.0, abs=0.1)
    assert m.move_pct == pytest.approx(40 * math.sqrt(years), abs=0.05)
    # normal days explain part of the variance; the rest is priced for the results day
    assert 0 < m.event_move_pct < m.move_pct
    calm = expected_move(500, 500, c, p, 30, normal_daily_pct=10)  # normal days explain it all
    assert calm.event_move_pct == 0.0


def test_quote_mid():
    assert mid({"buyPrice1": 10, "sellPrice1": 12, "lastPrice": 50}) == 11
    assert mid({"buyPrice1": 0, "sellPrice1": 12, "lastPrice": 11.5}) == 11.5
    assert mid({"buyPrice1": 0, "sellPrice1": 0, "lastPrice": 0}) is None
