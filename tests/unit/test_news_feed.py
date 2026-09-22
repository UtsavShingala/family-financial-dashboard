from datetime import UTC, datetime, timedelta

from financial_dashboard.collect.news.rss import clean_text, is_noise
from financial_dashboard.read.news_feed import Story, merge, same_story, topic_of, weight

T0 = datetime(2026, 9, 22, 6, 0, tzinfo=UTC)


def story(title: str, source: str, minutes: int = 0, official: bool = False) -> Story:
    return Story(
        title,
        f"https://x/{source}/{minutes}",
        source,
        "",
        T0 + timedelta(minutes=minutes),
        "Economy",
        official,
    )


def test_the_words_of_a_headline_decide_its_topic():
    assert (
        topic_of("RBI keeps repo rate unchanged at 5.5%, policy stance neutral", "", "Markets")
        == "Policy"
    )
    assert (
        topic_of("Brent crude jumps 4% as OPEC+ extends output cuts", "", "Economy")
        == "Commodities"
    )
    assert (
        topic_of("US Fed signals two more cuts; Trump presses on tariffs", "", "Economy") == "World"
    )
    assert (
        topic_of("Core sector growth eases as coal, oil output contracts", "", "Economy")
        == "Economy"
    )


def test_a_headline_with_no_telling_words_keeps_the_feed_topic():
    assert (
        topic_of("Drugs regulator plans curbs on doctors dispensing medicines", "", "Policy")
        == "Policy"
    )
    assert topic_of("A quiet afternoon", "", "Markets") == "Markets"


def test_official_feeds_keep_their_topic():
    assert topic_of("Crude oil prices and the rupee", "", "Policy", official=True) == "Policy"


def test_the_same_story_from_two_outlets_is_one_item_and_counts_both():
    a = story("RBI keeps repo rate unchanged at 5.5% in October policy", "et-economy", 0)
    b = story(
        "RBI keeps repo rate unchanged at 5.5%, retains neutral stance", "livemint-economy", 20
    )
    c = story("Gold hits record high on safe-haven demand", "et-markets", 30)
    out = merge([a, b, c])
    assert len(out) == 2
    rbi = next(s for s in out if "RBI" in s.title)
    assert rbi.source == "et-economy"  # the first to report it leads
    assert rbi.outlets == 2
    assert out[0].title.startswith("Gold")  # newest first


def test_short_or_different_headlines_are_not_merged():
    assert not same_story("Markets rally", "Markets rally")  # too few words to judge
    assert not same_story(
        "Sensex falls 800 points on FII selling", "Gold hits record high on safe-haven demand"
    )


def test_weight_favours_many_outlets_market_moving_words_and_official_sources():
    plain = story("Company opens new office in Pune", "et-economy")
    rbi = story("RBI cuts repo rate by 25 bps; inflation seen easing", "rbi", official=True)
    widely = story("Adani group shares fall after report", "et-markets")
    widely.also = [{"source": "livemint-markets"}, {"source": "business-standard-markets"}]
    assert weight(rbi) > weight(plain)
    assert weight(widely) > weight(plain)


def test_noise_and_notices_are_dropped_at_collection():
    assert is_noise("Quote of the day by Richard Branson")
    assert is_noise("Stocks to buy today: 5 picks from analysts")
    assert is_noise("General Remittance Advice against: Rakesh Kumar Gupta", "remittance|defaulter")
    assert not is_noise("Core sector growth eases as coal, oil output contracts")


def test_feed_summaries_lose_their_html():
    assert clean_text("<p>Rupee &amp; bonds <b>gain</b></p>") == "Rupee & bonds gain"


def test_one_story_worded_two_ways_is_merged():
    a = story("India to study US' Russia sanctions law, says Piyush Goyal", "et-world", 0)
    b = story(
        "India studying details of US tariffs on Russian oil buyers: Piyush Goyal",
        "livemint-news",
        30,
    )
    assert len(merge([a, b])) == 1


def test_two_different_market_days_are_not_merged():
    assert not same_story(
        "Sensex falls 800 points on FII selling", "Sensex rises 500 points on FII buying"
    )


def test_world_news_must_touch_the_market_to_be_shown():
    from financial_dashboard.read.news_feed import worth_showing

    local = story("Man shot by ICE in Austin says he still has bullet in his body", "livemint-news")
    local.topic = "World"
    trade = story("US to impose 25% tariffs on Indian steel exports", "et-world")
    trade.topic = "World"
    home = story("Core sector growth eases", "et-economy")
    assert not worth_showing(local)
    assert worth_showing(trade)
    assert worth_showing(home)  # the relevance test applies to World only


def test_american_domestic_news_is_dropped_even_when_it_says_a_market_word():
    """One market word is enough to pass, and US welfare and crime stories are full of them."""
    from financial_dashboard.read.news_feed import worth_showing

    for title in (
        "Social Security payment Sept 23: who gets paid this week",
        "What happens when a Social Security payment turns into a $20,000 debt",
        "Gill erupts at Dems after immigrant attacks Maryland teen",
    ):
        s = story(title, "et-world")
        s.topic = "World"
        assert not worth_showing(s), title


def test_war_and_trade_still_get_through():
    from financial_dashboard.read.news_feed import worth_showing

    for title in (
        "Israel strikes Iranian missile site as oil jumps 4%",
        "China curbs rare earth exports to the US",
    ):
        s = story(title, "et-world")
        s.topic = "World"
        assert worth_showing(s), title


def test_rbi_routine_operations_and_live_pages_are_noise():
    rbi_drop = "auction|money market operations|results? of|cut-?off|dated securit"
    assert is_noise("RBI to conduct Overnight Variable Rate Reverse Repo (VRRR) auction", rbi_drop)
    assert is_noise("Auction of Government of India Dated Security", rbi_drop)
    assert not is_noise("RBI keeps repo rate unchanged, cuts CRR by 50 bps", rbi_drop)
    assert is_noise("LIVE | Trump and Mamdani speak after meeting")
