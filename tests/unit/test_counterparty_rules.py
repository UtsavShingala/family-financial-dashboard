"""The 'from whom' rules, on text taken from real order filings (November 2026)."""

from financial_dashboard.extract.rules.counterparty import (
    counterparty,
    party_in_subject,
    party_in_table,
)

KRYSTAL = (
    "Name of the entity awarding the Commissionrate of Health Services (Maharashtra State)\n"
    "order(s)/contract(s);\n2 Significant terms and conditions Letter of Award (“LOA”) No. E-01"
)
BEDMUTHA = (
    "Name of the entity awarding the order(s)/contract(s) Department of Local Infrastructure\n"
    "Development, Ministry of\nInfrastructure development, Nepal\n"
    "Whether the order(s)/contract(s) is ordinary course\nof business?\nYes\n"
)
PREMIER = (
    "Name of the entity awarding the Order(s) / International Client\ncontract(s)\n"
    "b Significant terms and Conditions of Order(s) Manufacturing and Supply of Defence\n"
)
TEXMACO = (
    "Sl. Particulars Details\nNo Order 1 Order 2\n"
    "1. Name of the entity JSW Rail Infra Logistics Pvt JSW (South) Rail Logistics Pvt\n"
    "awarding the Ltd Ltd\norder(s)/contract(s)\n2. Significant terms and Manufacturing & Supply"
)
UNITED_DRILLING = (
    "Security ID - 522014 Security ID - UNIDT\n"
    "Sub: Receipt of Order from Vedanta Oil and Gas Limited\nDear Sir / Ma’am,\n"
    "Pursuant to Regulation 30 read with Schedule III"
)


def test_the_value_inside_the_label():
    assert party_in_table(KRYSTAL) == "Commissionrate of Health Services (Maharashtra State)"


def test_a_value_over_several_lines():
    assert party_in_table(BEDMUTHA) == (
        "Department of Local Infrastructure Development, Ministry of Infrastructure development, Nepal"
    )


def test_a_value_that_names_nobody_is_no_answer():
    assert party_in_table(PREMIER) is None


def test_two_orders_side_by_side_are_skipped_not_guessed():
    assert party_in_table(TEXMACO) is None


def test_the_letters_subject_line():
    assert party_in_table(UNITED_DRILLING) is None
    assert party_in_subject(UNITED_DRILLING, "United Drilling Tools Limited") == (
        "Vedanta Oil and Gas Limited"
    )


def test_the_order_of_sources_and_never_the_company_itself():
    assert counterparty("", KRYSTAL, "Krystal Integrated Services Ltd").startswith("Commissionrate")
    assert counterparty("", UNITED_DRILLING, "United Drilling Tools Ltd") == (
        "Vedanta Oil and Gas Limited"
    )
    assert counterparty("Order received from NTPC Limited for 5 MW", "", "X Ltd") == "NTPC Limited"
    assert counterparty("Order from Bharat Electronics", "", "Bharat Electronics Ltd") is None
