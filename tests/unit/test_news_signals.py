from pathlib import Path

import yaml

from financial_dashboard.read.news_signals import parse_rules, sectors_in, signals_in

CONFIG = Path(__file__).resolve().parents[2] / "config" / "news_signals.yaml"
R = parse_rules(yaml.safe_load(CONFIG.read_text(encoding="utf-8")))


def found(title: str) -> dict[str, str]:
    return {s.rule.id: s.direction for s in signals_in(title, R)}


def test_one_headline_can_carry_two_signals():
    assert found("Rupee gains for third day as crude eases, but volatility persists") == {
        "rupee": "up",
        "crude": "down",
    }


def test_the_direction_word_next_to_the_subject_wins():
    # "Rally" later in the headline belongs to something else
    assert (
        found("Oil Drops Below $100 as Iran Diplomacy, Hormuz Flows Stunt Rally")["crude"] == "down"
    )
    assert found("Gold price today: Why gold fell to $4,350 as stronger dollar") == {"gold": "down"}


def test_a_direction_word_just_before_the_subject_counts():
    assert found("Falling crude prices lift paint makers")["crude"] == "down"


def test_no_direction_word_means_no_signal():
    assert "crude" not in found("Investors wary of crude oil prices and AI risks")
    assert found("RBI keeps repo rate unchanged at 5.5%") == {}


def test_hawkish_fed_reads_as_leaning_to_higher_rates():
    assert found("Investors upbeat on hawkish Fed fighting inflation")["fed"] == "up"


def test_rbi_rule_needs_the_rbi_and_does_not_fire_on_the_fed():
    assert found("RBI cuts repo rate by 25 basis points")["rbi_rates"] == "down"
    assert "rbi_rates" not in found("US Fed cuts rates by 25 basis points")


def test_an_excluded_phrase_blocks_only_its_own_mention():
    assert "crude" not in found("Edible oil prices rise ahead of festive season")
    assert found("Oil India shares rise as crude jumps 4%")["crude"] == "up"


def test_the_effect_of_a_fall_is_the_reverse_of_a_rise():
    [crude_down] = [
        s for s in signals_in("Crude falls 3% on demand worries", R) if s.rule.id == "crude"
    ]
    assert {g.label for g in crude_down.helps} >= {"Oil marketing", "Paints", "Airlines"}
    assert {g.label for g in crude_down.hurts} == {"Oil producers"}
    [fii_out] = signals_in("FPIs sell Indian stocks worth Rs 9,000 crore this week", R)
    assert fii_out.rule.id == "foreign_flows" and fii_out.whole_market == "hurts"


def test_headlines_are_tagged_with_nse_industries():
    assert sectors_in("Cement prices rise as housing demand picks up", R) == [
        "Construction Materials",
        "Realty",
    ]
    assert "Healthcare" in sectors_in("USFDA clears generic drug plant", R)
    assert sectors_in("A quiet afternoon", R) == []
