from financial_dashboard.read.news import crore, filing_words, news_line, short_name


def test_company_names_lose_their_legal_suffix():
    assert short_name("Orient Cement Ltd") == "Orient Cement"
    assert short_name("Lippi Systems Ltd-$") == "Lippi Systems"
    assert short_name("Rail Vikas Nigam Limited") == "Rail Vikas Nigam"
    assert short_name("Ltd") == "Ltd"


def test_crore_uses_indian_grouping():
    assert crore(17.14) == "₹17.1 cr"
    assert crore(5.0) == "₹5 cr"
    assert crore(3000) == "₹3,000 cr"
    assert crore(125000) == "₹1,25,000 cr"


def test_the_rvnl_example_reads_as_one_plain_sentence():
    n = news_line(
        "ORDER_WIN",
        "Rail Vikas Nigam Ltd",
        "Award of Order / Receipt of Order",
        "Intimation of Letter of Award.",
        3000.0,
        0.052,
        counterparty="Central Railway",
    )
    assert n["line"] == (
        "Rail Vikas Nigam won an order worth ₹3,000 cr from Central Railway. "
        "That is about 5% of the company's market value."
    )
    assert n["detail"] is None  # "Intimation of Letter of Award" says nothing new


def test_an_order_without_a_trusted_value_says_so_plainly():
    n = news_line(
        "ORDER_WIN",
        "Waaree Energies Ltd",
        "Award of Order",
        "Intimation of Letter of Award.",
        None,
        None,
    )
    assert n["line"] == "Waaree Energies won an order. No value was found in the filing."


def test_a_huge_order_is_described_in_multiples_of_the_company():
    n = news_line("ORDER_WIN", "Tiny Ltd", "", "", 161.0, 1.41)
    assert "1.4 times the company's whole market value" in n["line"]


def test_the_sub_category_names_the_route_and_the_person():
    raise_ = news_line(
        "FUND_RAISE", "Share India Securities Ltd", "Preferential Issue", "", None, None
    )
    assert (
        raise_["line"]
        == "Share India Securities is raising money through a preferential issue of shares."
    )
    exit_ = news_line(
        "KMP_EXIT",
        "Orient Cement Ltd",
        "Resignation of Chief Financial Officer (CFO)",
        "",
        None,
        None,
    )
    assert exit_["line"] == "Orient Cement's chief financial officer (CFO) resigned."


def test_results_name_the_quarter_and_dividends_the_amount():
    r = news_line(
        "RESULT",
        "Augmont Enterprises Ltd",
        "Financial Results",
        "Unaudited standalone and consolidated financial results for the quarter ended 30th June 2026.",
        None,
        None,
    )
    assert (
        r["line"]
        == "Augmont Enterprises published its financial results for the quarter ended June 2026."
    )
    d = news_line(
        "DIVIDEND", "ITC Ltd", "Dividend", "Final dividend of Rs. 6.50 per equity share", None, None
    )
    assert d["line"] == "ITC declared or updated a dividend of ₹6.5 per share."


def test_a_model_summary_replaces_the_template_and_bse_words():
    n = news_line(
        "ORDER_WIN",
        "RVNL",
        "Award of Order",
        "The Company has informed the Exchange about an order worth Rs 3000 crore",
        3000.0,
        0.05,
        summary="RVNL won a Rs 3,000 crore EPC order from Central Railway for track doubling",
    )
    assert n["line"].startswith(
        "RVNL won a Rs 3,000 crore EPC order from Central Railway for track doubling."
    )
    assert n["line"].endswith("That is about 5% of the company's market value.")
    assert n["detail"] is None


def test_paperwork_headlines_are_dropped_and_useful_ones_trimmed():
    assert filing_words("Press Release", "Press Release / Media Release") is None
    assert filing_words("Announcement under Regulation 30 (LODR) - Press Release", "x") is None
    assert filing_words("Resignation of CFO", "Resignation of CFO") is None
    useful = filing_words(
        "Indo Count Industries Limited has informed the Exchange regarding Resumption of operation at the Bhilad, Gujarat Facility.",
        "Strikes /Lockouts / Disturbances",
    )
    assert useful == "Resumption of operation at the Bhilad, Gujarat Facility"
    trimmed = filing_words(
        "Pursuant to Regulation 30 of SEBI (LODR) Regulations, 2015, please be informed that the Board approved the raising of funds by way of Preferential Issue.",
        "Raising of Funds",
    )
    assert trimmed == "The Board approved the raising of funds by way of Preferential Issue"


def test_an_untrusted_amount_is_never_passed_into_the_sentence():
    # the caller passes value_cr only when the event was sized; a press release is never sized
    n = news_line(
        "PRESS_RELEASE", "Symbiotec Pharmalab Ltd", "Press Release", "Press Release", None, None
    )
    assert n["line"] == "Symbiotec Pharmalab issued a press release."


def test_the_client_is_read_from_an_order_headline():
    from financial_dashboard.read.news import party_in_headline

    assert (
        party_in_headline(
            "Dilip Buildcon Limited has been declared as L-1 bidder by REC Power Development and "
            "Consultancy Limited (RECPDCL) for Development of Transmission",
            "Dilip Buildcon Ltd",
        )
        == "REC Power Development and Consultancy Limited"
    )
    assert party_in_headline("Receipt of order from ONGC", "X Ltd") == "ONGC"
    assert (
        party_in_headline("receipt of order from Overseas entity is submitted herewith", "X Ltd")
        == "Overseas entity"
    )


def test_a_subsidiary_that_received_the_order_is_not_the_client():
    from financial_dashboard.read.news import party_in_headline

    assert (
        party_in_headline(
            "Receipt of orders by Replus Engitech Private Limited, a subsidiary", "Waaree"
        )
        is None
    )
    assert party_in_headline("Receipt of order from the Company itself", "X Ltd") is None
    assert (
        party_in_headline(
            "Contract for lifting coal by Refex Industries Limited", "Refex Industries Ltd"
        )
        is None
    )


def test_a_name_cut_off_by_bse_is_dropped():
    from financial_dashboard.read.news import party_in_headline

    assert party_in_headline("Company has received an order from National ....", "X Ltd") is None


def test_the_order_line_uses_the_headline_client_and_ratings_read_the_headline():
    n = news_line(
        "ORDER_WIN",
        "Dilip Buildcon Ltd",
        "Award of Order",
        "Dilip Buildcon Limited has been declared as L-1 bidder by REC Power Development and "
        "Consultancy Limited (RECPDCL) for Development",
        1265.0,
        0.185,
    )
    assert n["line"].startswith(
        "Dilip Buildcon won an order worth ₹1,265 cr from REC Power Development and Consultancy Limited."
    )
    r = news_line(
        "CREDIT_RATING",
        "Thomas Cook (India) Ltd",
        "Credit Rating",
        "Intimation for re-affirmation of credit rating of the Company",
        None,
        None,
    )
    assert r["line"] == "Thomas Cook (India)'s credit rating was reaffirmed."


def test_possessive_of_a_name_ending_in_s():
    n = news_line(
        "KMP_EXIT",
        "Lippi Systems Ltd-$",
        "Resignation of Chief Financial Officer (CFO)",
        "",
        None,
        None,
    )
    assert n["line"] == "Lippi Systems' chief financial officer (CFO) resigned."


def test_a_press_release_says_its_title_when_it_has_one():
    head = 'Hyundai Motor India Limited has informed the Exchange regarding a press release dated May 01, 2026, titled "Hyundai Motor India clocks &#8377;500 crore and 51,902 units in April".'
    n = news_line("PRESS_RELEASE", "Hyundai Motor India Ltd", "Press Release", head, None, None)
    assert n["line"].endswith(
        "said: “Hyundai Motor India clocks ₹500 crore and 51,902 units in April”."
    )
    for dull in (
        "Press Release for Q1 FY 27 Results",
        "Newspaper Publication for Notice of Board Meeting",
    ):
        head = f'X Limited has informed the Exchange regarding a press release dated May 27, 2026, titled "{dull}".'
        assert (
            news_line("PRESS_RELEASE", "X Ltd", "Press Release", head, None, None)["line"]
            == "X issued a press release."
        )


def test_a_client_name_loses_the_next_row_letter():
    for raw in ("Western Railway b)", "Western Railway b.", "Western Railway, b)"):
        n = news_line("ORDER_WIN", "RITES Ltd", "Award of Order", "", None, None, counterparty=raw)
        assert "from Western Railway." in n["line"]
    n = news_line(
        "ORDER_WIN",
        "X Ltd",
        "Award of Order",
        "",
        None,
        None,
        counterparty="Hindustan Unilever Ltd",
    )
    assert "from Hindustan Unilever Ltd." in n["line"]


def test_an_unnamed_executive_reads_as_a_sentence():
    n = news_line("KMP_EXIT", "Carysil Ltd", "Change in Management", "", None, None)
    assert n["line"] == "A senior executive of Carysil resigned."


def test_a_cancelled_order_is_not_called_a_win():
    head = "Cancellation of Letter of Award received from East Coast Railway"
    n = news_line(
        "ORDER_WIN",
        "Rail Vikas Nigam Ltd",
        "Award of Order",
        head,
        None,
        None,
        counterparty="East Coast Railway",
    )
    assert (
        n["line"]
        == "An order from East Coast Railway to Rail Vikas Nigam was cancelled or withdrawn."
    )
    head = "Policy for Determination of materiality: receipt of order"  # "determination" is not one
    assert (
        "won an order"
        in news_line("ORDER_WIN", "X Ltd", "Award of Order", head, None, None)["line"]
    )
