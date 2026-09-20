"""The order-book rule, tested on the two real filings that exposed the mistake (20 Sep 2026)."""

from financial_dashboard.extract.rules.order_win import extract_order_value, is_book_figure

# Welspun Enterprises: the dashboard showed 2,433 cr (21% of the company). The new orders add 297.66 cr.
WELSPUN = (
    "Welspun Michigan Engineers Limited has received Letters of Award in the urban water and "
    "wastewater infrastructure sector. With the receipt of the aforesaid LOAs, WMEL's order book "
    "as of June, 2026 increased from ~ ₹2,135 Crore to ~ ₹2,432.66 Crore, representing an "
    "addition of ~ ₹297.66 Crore (excluding GST & price escalation)."
)

# Ashapuri Gold: the dashboard showed 170 cr (106% of the company). That is the whole order book;
# the order itself is stated in kilograms of jewellery, with no rupee value.
ASHAPURI = (
    "The Company has received an order of approximately 115 kg of gold jewellery. "
    "j) Current Order Book Status gold jewellery orders, including the order referred to above. "
    "The approximate value of the current order book is INR 170 crores. Thanking you,"
)


def test_new_order_is_sized_by_the_addition_not_the_order_book():
    ov = extract_order_value("Receipt of Letter of Award", WELSPUN)
    assert ov is not None and ov.value_cr == 297.66
    assert "addition of" in ov.evidence


def test_a_filing_that_only_states_the_order_book_is_left_unsized():
    assert (
        extract_order_value("The Details of Order Recived by the Company are enclosed.", ASHAPURI)
        is None
    )


def test_book_cue_only_counts_when_it_is_the_nearest_cue():
    flat = " ".join(WELSPUN.split())
    assert is_book_figure(flat, flat.index("₹2,135"))
    assert is_book_figure(flat, flat.index("₹2,432.66"))
    assert not is_book_figure(flat, flat.index("₹297.66"))
    plain = "The Company has bagged an order worth Rs. 161 crores from an International Entity."
    assert not is_book_figure(plain, plain.index("Rs. 161"))


def test_evidence_window_is_cut_on_whole_words():
    body = (
        ("lorem ipsum dolor sit amet " * 12)
        + "an order valued at Rs. 40 crore was received "
        + ("consectetur adipiscing elit " * 12)
    )
    ov = extract_order_value("", body)
    assert ov is not None and ov.value_cr == 40
    first, last = ov.evidence.split()[0], ov.evidence.split()[-1]
    assert first in {"lorem", "ipsum", "dolor", "sit", "amet"}
    assert last in {"consectetur", "adipiscing", "elit"}
