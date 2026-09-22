from datetime import date

import pytest

from financial_dashboard.portfolio.holdings import Lot
from financial_dashboard.portfolio.performance import (
    Bar,
    Series,
    against_benchmark,
    basket_return,
    value_history,
)

D = [date(2026, 9, d) for d in (14, 15, 16, 17, 18)]


def flat(prices: list[float]) -> Series:
    """A series with no corporate action: prev_close is simply yesterday's close."""
    return Series([Bar(D[i], p, prices[i - 1] if i else None) for i, p in enumerate(prices)])


def test_without_a_corporate_action_adjusted_prices_equal_closes():
    s = flat([100, 102, 101, 105, 110])
    assert [round(v, 6) for v in s.values] == [100, 102, 101, 105, 110]


def test_a_two_for_one_split_does_not_show_as_a_fifty_percent_fall():
    # 200 -> split 1:2 on the 16th: NSE sets that day's prev_close to 100, the stock closes at 101
    s = Series(
        [
            Bar(D[0], 198, None),
            Bar(D[1], 200, 198),
            Bar(D[2], 101, 100),
            Bar(D[3], 103, 101),
        ]
    )
    assert s.at(D[3]) == 103
    assert s.at(D[1]) == pytest.approx(100.0)  # in today's share terms
    assert s.at(D[0]) == pytest.approx(99.0)


def test_a_day_without_a_trade_keeps_the_last_price_and_before_history_is_none():
    s = Series([Bar(D[0], 50, None), Bar(D[2], 55, 50)])
    assert s.at(D[1]) == 50
    assert s.at(date(2026, 9, 1)) is None
    assert s.on_or_after(D[1]) == (D[2], 55)
    assert s.on_or_after(date(2026, 10, 1)) is None


def test_value_history_adds_a_lot_only_from_its_buy_date():
    series = {"A": flat([100, 102, 101, 105, 110])}
    lots = [Lot(1, "A", 10, 90.0, buy_date=None), Lot(2, "A", 5, 101.0, buy_date=D[2])]
    h = value_history(D, lots, series)
    assert h[0] == {"date": "2026-09-14", "value": 1000.0, "invested": 900.0}
    assert h[2] == {"date": "2026-09-16", "value": 1515.0, "invested": 1405.0}
    assert h[4]["value"] == 1650.0


def test_value_history_leaves_out_a_company_with_no_prices_on_both_sides():
    series = {"A": flat([100, 100, 100, 100, 100])}
    lots = [Lot(1, "A", 1, 80.0), Lot(2, "UNLISTED", 100, 10.0)]
    h = value_history(D, lots, series)
    assert h[-1] == {"date": "2026-09-18", "value": 100.0, "invested": 80.0}


def test_basket_return_weights_by_quantity_and_reports_coverage():
    series = {"A": flat([100, 100, 100, 100, 110]), "B": flat([50, 50, 50, 50, 45])}
    lots = [Lot(1, "A", 10, 1.0), Lot(2, "B", 20, 1.0), Lot(3, "C", 1, 1.0)]
    r = basket_return(lots, series, D[0], D[4])
    assert r == {"pct": 0.0, "lots_covered": 2, "lots_total": 3}  # +100 and -100 cancel


def test_against_benchmark_puts_the_same_rupees_in_on_the_same_day():
    series = {"A": flat([100, 100, 100, 100, 120])}
    bench = flat([200, 200, 210, 210, 220])
    lots = [Lot(1, "A", 10, 100.0, buy_date=D[1])]  # 1000 rupees on the 15th
    r = against_benchmark(lots, series, bench, D[4])
    assert r["stocks_value"] == 1200.0
    assert r["benchmark_value"] == 1100.0  # 5 units at 200 -> 220
    assert r["stocks_pct"] == 20.0 and r["benchmark_pct"] == 10.0
    assert r["ahead_by"] == 100.0


def test_lots_without_a_date_or_older_than_the_history_are_skipped_not_guessed():
    series = {"A": flat([100, 100, 100, 100, 120])}
    bench = flat([200, 200, 210, 210, 220])
    lots = [Lot(1, "A", 10, 100.0), Lot(2, "A", 10, 100.0, buy_date=date(2020, 1, 1))]
    r = against_benchmark(lots, series, bench, D[4])
    assert r["lots_covered"] == 0 and r["lots_skipped"] == 2
    assert r["stocks_pct"] is None and r["ahead_by"] is None


# --- splits the price file forgot to adjust for -------------------------------------------


def test_a_normal_day_keeps_the_files_previous_close():
    from financial_dashboard.portfolio.performance import adjusted_prev

    assert adjusted_prev(100.0, 108.0) == 100.0
    assert adjusted_prev(100.0, 82.0) == 100.0


def test_an_unadjusted_split_is_read_off_the_jump():
    """MCX, 2 January 2026: a 1:5 split, and NSE still sent the pre-split 10,989."""
    from financial_dashboard.portfolio.performance import adjusted_prev

    assert round(adjusted_prev(10989.0, 2216.0), 1) == 2197.8


def test_a_consolidation_works_the_same_way_upwards():
    from financial_dashboard.portfolio.performance import adjusted_prev

    assert round(adjusted_prev(20.0, 195.0), 1) == 200.0  # ten shares became one


def test_an_unexplained_gap_is_treated_as_a_flat_day_not_a_crash():
    from financial_dashboard.portfolio.performance import adjusted_prev

    assert adjusted_prev(100.0, 45.0) == 45.0  # 2.22 is neither a 1:2 nor a 2:5


def test_the_series_stays_continuous_across_an_unadjusted_split():
    from financial_dashboard.portfolio.performance import Bar, Series

    bars = [
        Bar(date(2026, 1, 1), 10989.0, 10900.0),
        Bar(date(2026, 1, 2), 2216.0, 10989.0),  # the split, unadjusted in the file
        Bar(date(2026, 1, 5), 2260.0, 2216.0),
    ]
    values = Series(bars).values
    # yesterday's 10,989 is worth 2,197.8 in today's shares, not 10,989
    assert round(values[0], 1) == 2197.8
    assert round(values[0] / values[1] - 1, 3) == -0.008
