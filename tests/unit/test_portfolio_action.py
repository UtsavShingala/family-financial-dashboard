from financial_dashboard.portfolio.action import decide, trim_threshold
from financial_dashboard.portfolio.health import Observation


def caution(code: str) -> Observation:
    return Observation(code, "caution", f"{code} text")


RESULTS = Observation("results_soon", "info", "Results are due in 3 days.")
GOOD = Observation("above_long_avg", "good", "Price is above its 200-day average.")
# three cautions, but only two kinds: the first two are the same fact told twice
WEAK = [caution("below_long_avg"), caution("far_from_high"), caution("lags_index")]


def test_the_trim_line_rises_when_there_are_few_stocks():
    assert trim_threshold(20) == 25.0
    assert trim_threshold(8) == 25.0
    assert round(trim_threshold(7), 1) == 28.6
    assert round(trim_threshold(3), 1) == 66.7


def test_a_quiet_stock_is_a_hold_and_quotes_its_good_signs():
    a = decide([GOOD], weight_pct=12.0, n_positions=7)
    assert a.code == "hold"
    assert a.reasons == [GOOD.text]
    assert a.also is None
    assert a.label == "No warnings"


def test_results_due_wins_over_everything_and_mentions_the_next_rule():
    a = decide([RESULTS, *WEAK, caution("loss_making")], weight_pct=10.0, n_positions=7)
    assert a.code == "watch_results"
    assert a.also == "It would also be flagged: warnings in 2 areas."


def test_a_heavy_position_is_trim_with_the_line_for_this_many_stocks():
    a = decide([caution("heavy_weight")], weight_pct=33.0, n_positions=7)
    assert a.code == "trim"
    assert "33%" in a.why and "29%" in a.why and "7 stocks" in a.why
    assert a.label == "33% of the portfolio"  # a size, never "trim" or "sell"


def test_the_same_weight_is_not_trim_in_a_three_stock_portfolio():
    a = decide([caution("heavy_weight")], weight_pct=33.0, n_positions=3)
    assert a.code == "hold"


def test_a_single_stock_portfolio_is_never_told_to_trim():
    assert decide([caution("very_heavy_weight")], weight_pct=100.0, n_positions=1).code == "hold"


def test_price_warnings_alone_are_not_a_review():
    """Below its averages, off its high and behind the index is one opinion said three ways."""
    a = decide(WEAK, weight_pct=10.0, n_positions=7)
    assert a.code == "hold"
    assert "about price" in a.why
    assert len(a.reasons) == 3  # every one of them is still shown


def test_two_areas_of_warning_mean_review_and_are_named():
    a = decide([*WEAK, caution("loss_making")], weight_pct=10.0, n_positions=7)
    assert a.code == "review"
    assert "3 different warning signs" in a.why
    assert "price weakness" in a.why and "no profit" in a.why


def test_one_weak_trend_reported_three_ways_is_one_warning_not_three():
    same = [caution("below_long_avg"), caution("weak_both_avgs"), caution("vs_short_avg")]
    assert decide(same, weight_pct=10.0, n_positions=7).code == "hold"


def test_a_falling_price_and_a_fall_from_its_high_are_one_kind():
    """In a weak market nearly every stock trips both, which is why they are not two warnings."""
    both = [caution("below_long_avg"), caution("far_from_high")]
    assert decide(both, weight_pct=10.0, n_positions=7).code == "hold"


def test_the_company_accounts_are_separate_evidence_from_its_price():
    obs = [caution("far_from_high"), caution("loss_making")]
    a = decide(obs, weight_pct=10.0, n_positions=7)
    assert a.code == "review"
    assert "price weakness" in a.why and "no profit" in a.why


def test_two_warnings_from_the_accounts_alone_are_not_a_review():
    a = decide(
        [caution("dear_vs_industry"), caution("weak_returns")], weight_pct=5.0, n_positions=7
    )
    assert a.code == "hold"
    assert "about the accounts" in a.why


def test_expensive_with_a_weak_price_is_a_review():
    a = decide(
        [caution("dear_vs_industry"), caution("far_from_high")], weight_pct=5.0, n_positions=7
    )
    assert a.code == "review"
    assert "expensive" in a.why and "price weakness" in a.why


def test_weight_and_liquidity_do_not_count_towards_the_three():
    obs = [caution("heavy_weight"), caution("sme"), caution("below_long_avg")]
    a = decide(obs, weight_pct=10.0, n_positions=7)
    assert a.code == "hard_to_exit"  # one stock caution + thin trading, but not a review


def test_a_big_loss_with_a_weak_trend_is_one_fall_seen_twice():
    # below the buy price and below the averages: both are the price, so no review on their own
    a = decide([caution("big_loss"), caution("below_long_avg")], weight_pct=5.0, n_positions=7)
    assert a.code == "hold"
    assert "price" in a.why


def test_a_big_loss_with_weak_accounts_is_review():
    a = decide([caution("big_loss"), caution("loss_making")], weight_pct=5.0, n_positions=7)
    assert a.code == "review"
    assert "loss on your price" in a.why and "no profit" in a.why


def test_a_big_loss_alone_is_not_enough():
    assert decide([caution("big_loss")], weight_pct=5.0, n_positions=7).code == "hold"


def test_trim_and_review_together_give_trim_and_say_so():
    a = decide(
        [caution("heavy_weight"), *WEAK, caution("loss_making")], weight_pct=33.0, n_positions=7
    )
    assert a.code == "trim"
    assert a.also == "It would also be flagged: warnings in 2 areas."


def test_a_hold_with_one_warning_shows_it_instead_of_reading_as_all_clear():
    a = decide([caution("far_from_high"), GOOD], weight_pct=5.0, n_positions=7)
    assert a.code == "hold"
    assert "One warning sign" in a.why
    assert a.reasons == ["far_from_high text"]
    assert a.label == "1 warning"
