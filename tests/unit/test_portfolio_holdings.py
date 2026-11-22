from datetime import date

import pytest

from financial_dashboard.portfolio.holdings import (
    HoldingError,
    Lot,
    Quote,
    _clean,
    add_weights,
    position,
    totals,
)

Q = Quote(close=120.0, prev_close=100.0, as_of=date(2026, 9, 18))


def test_two_lots_become_one_line_at_the_average_price():
    lots = [Lot(1, "INE000A01001", 10, 100.0), Lot(2, "INE000A01001", 30, 120.0)]
    p = position(lots, Q)
    assert p["qty"] == 40
    assert p["avg_price"] == 115.0
    assert p["invested"] == 4600.0
    assert p["value"] == 4800.0
    assert p["pnl"] == 200.0
    assert p["pnl_pct"] == 4.35


def test_day_change_uses_the_previous_close():
    p = position([Lot(1, "X", 10, 50.0)], Q)
    assert p["day_change"] == 200.0
    assert p["day_change_pct"] == 20.0


def test_first_session_on_record_has_no_day_change():
    p = position([Lot(1, "X", 10, 50.0)], Quote(120.0, None, date(2026, 9, 18)))
    assert p["value"] == 1200.0
    assert p["day_change"] is None


def test_unpriced_position_keeps_its_cost_but_has_no_value_or_profit():
    p = position([Lot(1, "X", 10, 50.0)], None)
    assert p["invested"] == 500.0
    assert p["value"] is None and p["pnl"] is None


def test_totals_leave_unpriced_positions_out_of_profit():
    priced = position([Lot(1, "A", 10, 100.0)], Q)  # 1000 -> 1200
    unpriced = position([Lot(2, "B", 5, 200.0)], None)  # 1000, no price
    t = totals([priced, unpriced])
    assert t["invested"] == 2000.0
    assert t["value"] == 1200.0
    assert t["pnl"] == 200.0
    assert t["pnl_pct"] == 20.0  # against the 1000 that has a price, not all 2000
    assert t["unpriced_positions"] == 1
    assert t["unpriced_invested"] == 1000.0
    assert t["day_change_pct"] == 20.0


def test_empty_portfolio_totals_do_not_divide_by_zero():
    t = totals([])
    assert t["value"] == 0 and t["pnl_pct"] is None and t["day_change_pct"] is None


def test_weights_cover_priced_positions_only():
    a = position([Lot(1, "A", 30, 100.0)], Q)  # value 3600
    b = position([Lot(2, "B", 10, 100.0)], Q)  # value 1200
    c = position([Lot(3, "C", 10, 100.0)], None)
    add_weights([a, b, c])
    assert a["weight_pct"] == 75.0
    assert b["weight_pct"] == 25.0
    assert c["weight_pct"] is None


@pytest.mark.parametrize(("qty", "buy_price"), [(0, 10), (-1, 10), (5, 0), (5, -2)])
def test_bad_quantity_or_price_is_refused(qty, buy_price):
    with pytest.raises(HoldingError):
        _clean(qty, buy_price, None, None)


def test_owner_and_note_are_trimmed_and_blank_becomes_none():
    out = _clean(1, 1, "  Papa ", "   ")
    assert out["owner"] == "Papa"
    assert out["note"] is None


def test_a_buy_date_in_the_future_is_refused():
    from datetime import date

    import pytest

    from financial_dashboard.portfolio.holdings import HoldingError, check_dates

    today = date(2026, 11, 22)
    check_dates({1: date(2024, 3, 15), 2: None, 3: today}, today)  # past, cleared, today: fine
    with pytest.raises(HoldingError):
        check_dates({1: date(2024, 3, 15), 2: date(2026, 12, 1)}, today)
