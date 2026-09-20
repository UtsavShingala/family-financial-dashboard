from datetime import date, timedelta

from financial_dashboard.portfolio.health import HoldingFacts, check
from financial_dashboard.portfolio.performance import Bar, Series

TODAY = date(2026, 9, 18)


def series(prices: list[float]) -> Series:
    """One bar per calendar day ending today; enough for the rules, which count sessions."""
    start = TODAY - timedelta(days=len(prices) - 1)
    return Series(
        [
            Bar(start + timedelta(days=i), p, prices[i - 1] if i else None)
            for i, p in enumerate(prices)
        ]
    )


def codes(f: HoldingFacts) -> list[str]:
    return [o.code for o in check(f)]


def test_a_short_history_stays_silent_about_trend_instead_of_guessing():
    f = HoldingFacts(series([100.0] * 10), TODAY)
    assert codes(f) == []


def test_a_long_fall_is_flagged_against_both_averages_and_the_high():
    falling = [200 - i * 0.5 for i in range(220)]  # 200 down to about 90
    got = codes(HoldingFacts(series(falling), TODAY))
    assert "below_long_avg" in got
    assert "weak_both_avgs" in got
    assert "far_from_high" in got


def test_a_steady_rise_reads_as_good_and_near_its_high():
    rising = [100 + i * 0.5 for i in range(220)]
    got = check(HoldingFacts(series(rising), TODAY))
    assert {"above_long_avg", "near_high"} <= {o.code for o in got}
    assert all(o.tone != "caution" for o in got)


def test_with_fifty_to_two_hundred_sessions_only_the_short_average_is_used():
    got = codes(HoldingFacts(series([100.0] * 59 + [90.0]), TODAY))
    assert "vs_short_avg" in got
    assert "below_long_avg" not in got


def test_a_big_loss_says_how_much_is_needed_to_get_back_to_even():
    got = check(HoldingFacts(series([100.0] * 5), TODAY, pnl_pct=-50.0))
    loss = next(o for o in got if o.code == "big_loss")
    assert "down 50%" in loss.text and "100%" in loss.text
    assert loss.tone == "caution"


def test_concentration_has_two_levels():
    assert "heavy_weight" in codes(HoldingFacts(series([1.0] * 5), TODAY, weight_pct=30.0))
    assert "very_heavy_weight" in codes(HoldingFacts(series([1.0] * 5), TODAY, weight_pct=45.0))
    assert codes(HoldingFacts(series([1.0] * 5), TODAY, weight_pct=12.0)) == []


def test_lagging_the_index_by_ten_points_over_three_months_is_flagged():
    stock = series([100.0] * 99 + [85.0])
    bench = series([100.0] * 99 + [102.0])
    got = check(HoldingFacts(stock, TODAY, bench=bench))
    lag = next(o for o in got if o.code == "lags_index")
    assert "17 points behind" in lag.text


def test_results_inside_ten_days_are_mentioned_and_later_ones_are_not():
    assert "results_soon" in codes(HoldingFacts(series([1.0] * 5), TODAY, results_in_days=3))
    assert "results_soon" not in codes(HoldingFacts(series([1.0] * 5), TODAY, results_in_days=25))


def test_sme_wins_over_the_generic_thin_trading_note():
    got = codes(HoldingFacts(series([1.0] * 5), TODAY, is_sme=True, is_illiquid=True))
    assert got == ["sme"]


def test_cautions_come_first():
    f = HoldingFacts(
        series([1.0] * 5),
        TODAY,
        weight_pct=50.0,
        results_in_days=2,
        recent_deals=[{"client": "ABC Fund", "side": "S", "value_cr": 12.5, "days_ago": 4}],
    )
    tones = [o.tone for o in check(f)]
    assert tones == sorted(tones, key=["caution", "good", "info"].index)
    assert tones[0] == "caution"


def test_a_wild_stock_is_described_as_choppy():
    wild = [100.0 * (1.06 if i % 2 else 0.95) for i in range(60)]
    assert "choppy" in codes(HoldingFacts(series(wild), TODAY))
