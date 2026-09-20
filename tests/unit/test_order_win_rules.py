from financial_dashboard.extract.rules.order_win import extract_order_value


def test_headline_crore():
    ov = extract_order_value(
        "Intimation for receipt of order worth Rs. 161 crores from a client", ""
    )
    assert ov and ov.source == "headline" and ov.value_cr == 161 and ov.currency == "INR"


def test_rupee_symbol_and_commas():
    ov = extract_order_value(
        "", "The Company has bagged an order valued at ₹2,400.50 crore from NHAI."
    )
    assert ov and ov.value_cr == 2400.5 and ov.unit == "crore"


def test_lakh_converts():
    ov = extract_order_value("", "Received a purchase order of Rs. 85 lakhs.")
    assert ov and ov.value_cr == 0.85


def test_plain_rupees_converts():
    ov = extract_order_value(
        "", "Order value: Rs. 12,50,00,000/- (Rupees Twelve Crore Fifty Lakh only)"
    )
    assert ov and ov.value_cr == 12.5


def test_usd_recorded_not_converted():
    ov = extract_order_value("", "Awarded a contract worth USD 12 million by an overseas customer.")
    assert ov and ov.currency == "USD" and ov.value_cr is None and ov.amount == 12


def test_prefers_keyword_sentence_over_noise():
    body = "Scrip Code: 539760. Page 1 of 2. Rs. 5 per share dividend. The order is valued at Rs. 40 crore."
    ov = extract_order_value("", body)
    assert ov and ov.value_cr == 40


def test_none_when_no_amount():
    assert (
        extract_order_value("Award of order", "We are pleased to inform receipt of an order.")
        is None
    )
