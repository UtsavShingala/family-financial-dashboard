from datetime import date

import pytest

from financial_dashboard.portfolio.holdings import Lot
from financial_dashboard.portfolio.ledger import (
    LedgerError,
    Sale,
    apply_sales,
    dividend_per_share,
    dividends,
    qty_on,
    xirr,
)

A = "INE000A01011"


def lot(i, qty, price, d=None, owner=None, isin=A):
    return Lot(i, isin, qty, price, owner, d)


def test_a_sale_uses_the_oldest_purchase_first():
    lots = [lot(2, 10, 200, date(2024, 6, 1)), lot(1, 10, 100, date(2023, 1, 1))]
    still, matched = apply_sales(lots, [Sale(1, A, 15, 300, date(2025, 1, 1))])
    assert [(m.lot_id, m.qty) for m in matched] == [(1, 10), (2, 5)]
    assert sum(m.profit for m in matched) == 10 * 200 + 5 * 100
    assert [(x.id, x.qty) for x in still] == [(2, 5)]


def test_an_undated_purchase_counts_as_the_oldest():
    lots = [lot(1, 5, 100, date(2023, 1, 1)), lot(2, 5, 50)]
    _, matched = apply_sales(lots, [Sale(1, A, 5, 80, date(2025, 1, 1))])
    assert matched[0].lot_id == 2


def test_sales_stay_within_their_owner():
    lots = [lot(1, 10, 100, owner="Papa"), lot(2, 10, 100, owner="Utsav")]
    still, _ = apply_sales(lots, [Sale(1, A, 10, 120, date(2025, 1, 1), owner="Utsav")])
    assert [(x.id, x.owner) for x in still] == [(1, "Papa")]


def test_selling_more_than_held_is_refused():
    with pytest.raises(LedgerError):
        apply_sales([lot(1, 5, 100)], [Sale(1, A, 6, 120, date(2025, 1, 1))])


def test_dividend_amounts_are_read_from_the_subject():
    assert dividend_per_share("Interim Dividend - Rs 22.25 Per Share") == 22.25
    assert dividend_per_share("Dividend - Re 0.50 Per Share") == 0.5
    assert dividend_per_share("Bonus 2:1") is None
    assert (
        dividend_per_share(
            "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Re 1/- Per Share"
        )
        is None
    )
    assert dividend_per_share("Special Dividend") is None  # no figure, no guess
    # several dividends in one line add up, and NSE shortens the wording
    tcs = "Interim Dividend - Rs 10 Per Share Special Dividend - Rs 66 Per Share"
    assert dividend_per_share(tcs) == 76
    assert dividend_per_share("Dividend - Rs 15.80 Per Sh") == 15.8
    assert dividend_per_share("Annual General Meeting/Dividend - Rs 0.05 Per Share") == 0.05


def test_a_dividend_before_a_split_counts_the_shares_of_that_time():
    # one share became five on 2 Jan 2026; 45 shares typed in later are 9 old ones
    late = Lot(1, A, 45, 100, entered_on=date(2026, 9, 21))
    split = {A: [(date(2026, 1, 2), 5.0)]}
    acts = [
        (A, date(2025, 8, 8), "Dividend - Rs 30 Per Share"),
        (A, date(2026, 8, 10), "Dividend - Rs 8 Per Share"),
    ]
    got = dividends([late], [], acts, date(2026, 12, 1), split)
    assert [(p.qty, p.amount) for p in got] == [(9, 270), (45, 360)]
    assert sum(p.assumed for p in got) == 630  # no buy date: all of it is an assumption
    # a split after the day it was typed in is not in the quantity, so nothing is undone for it
    early = Lot(1, A, 45, 100, entered_on=date(2025, 12, 1))
    assert dividends([early], [], acts[:1], date(2026, 12, 1), split)[0].qty == 45


def test_a_dated_purchase_rests_on_no_assumption():
    acts = [(A, date(2025, 8, 8), "Dividend - Rs 3 Per Share")]
    got = dividends([lot(1, 10, 100, date(2025, 1, 1))], [], acts, date(2026, 1, 1))
    assert got[0].amount == 30 and got[0].assumed == 0


def test_a_split_after_an_undated_purchase_was_typed_in_is_offered():
    from financial_dashboard.portfolio.splits import Resolved
    from financial_dashboard.read.portfolio import split_since_purchase

    # 10 old shares became 1 in October 2026; 100 shares at 40.17 had been typed in in September
    x = Lot(1, A, 100, 40.17, entered_on=date(2026, 9, 22))
    old = Resolved(date(2022, 3, 14), 2.0, False)
    new = Resolved(date(2026, 10, 19), 0.1, False)
    plan = split_since_purchase(x, [old, new])
    assert plan["new_qty"] == 10 and plan["new_price"] == pytest.approx(401.7)
    assert split_since_purchase(x, [old]) is None  # before it was typed in: cannot be told


def test_dividends_count_shares_held_the_day_before_the_ex_date():
    lots = [lot(1, 10, 100, date(2026, 9, 1)), lot(2, 5, 100, date(2026, 9, 10))]
    sales = [Sale(1, A, 4, 120, date(2026, 9, 20))]
    acts = [
        (A, date(2026, 9, 10), "Dividend - Rs 2 Per Share"),  # bought on the ex-date: not entitled
        (A, date(2026, 9, 25), "Interim Dividend - Rs 3 Per Share"),
        (A, date(2027, 1, 5), "Dividend - Rs 9 Per Share"),  # in the future: not yet
    ]
    got = dividends(lots, sales, acts, today=date(2026, 11, 22))
    assert [(p.ex_date, p.qty, p.amount) for p in got] == [
        (date(2026, 9, 10), 10, 20),
        (date(2026, 9, 25), 11, 33),
    ]
    assert qty_on(lots, sales, A, date(2026, 9, 1)) == 0


def test_xirr_of_a_known_return():
    # 100 out, 110 back exactly a year later: 10% a year
    assert xirr([(date(2025, 1, 1), -100), (date(2026, 1, 1), 110)]) == pytest.approx(
        0.10, abs=1e-6
    )
    # doubling in two years: about 41.4% a year
    assert xirr([(date(2024, 1, 1), -100), (date(2025, 12, 31), 200)]) == pytest.approx(
        0.4146, abs=1e-3
    )
    # a loss works too
    assert xirr([(date(2025, 1, 1), -100), (date(2026, 1, 1), 80)]) == pytest.approx(
        -0.20, abs=1e-6
    )


def test_xirr_has_no_answer_for_one_sided_or_too_short_flows():
    assert xirr([(date(2025, 1, 1), -100), (date(2025, 6, 1), -50)]) is None
    assert xirr([(date(2025, 1, 1), -100), (date(2025, 1, 3), 101)]) is None


def test_a_page_reading_bad_data_still_loads():
    still, matched = apply_sales(
        [lot(1, 5, 100)], [Sale(1, A, 8, 120, date(2025, 1, 1))], strict=False
    )
    assert still == [] and sum(m.qty for m in matched) == 5
