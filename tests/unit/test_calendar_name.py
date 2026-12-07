from financial_dashboard.read.calendar import display_name


def test_a_real_stored_name_is_kept():
    assert display_name("Tata Steel Ltd", "TATA STEEL LIMITED", "TATASTEEL") == "Tata Steel Ltd"


def test_a_name_that_is_only_the_symbol_gives_way_to_the_filed_name():
    assert display_name("STEELCITY", "Steel City Securities Limited", "STEELCITY") == (
        "Steel City Securities Limited"
    )


def test_with_nothing_better_the_symbol_is_shown_once():
    assert display_name(None, None, "STEELCITY") == "STEELCITY"
    assert display_name("STEELCITY", None, "STEELCITY") == "STEELCITY"
