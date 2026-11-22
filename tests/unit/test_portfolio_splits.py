from datetime import date, timedelta

from financial_dashboard.portfolio.performance import Bar
from financial_dashboard.portfolio.splits import describe, share_events, since

D0 = date(2024, 7, 1)


def bars(closes, prevs=None):
    out = []
    for i, c in enumerate(closes):
        pc = prevs[i] if prevs else (closes[i - 1] if i else c)
        out.append(Bar(D0 + timedelta(days=i), c, pc))
    return out


def test_an_adjusted_prev_close_reveals_a_split():
    # 1:10 split on day 2: NSE sends a previous close of 150 against 1,500 stored the day before
    b = bars([1500, 1510, 152, 155], prevs=[1500, 1500, 151, 152])
    ev = share_events(b)
    assert [(e.day, e.factor) for e in ev] == [(D0 + timedelta(days=2), 10)]


def test_a_file_that_failed_to_adjust_is_read_from_the_jump():
    # a 1:1 bonus where the file kept the old previous close: the close halves
    b = bars([400, 404, 203, 205], prevs=[400, 400, 404, 203])
    assert [e.factor for e in share_events(b)] == [2]


def test_ordinary_moves_and_dividend_adjustments_are_not_share_changes():
    # a 5% dividend adjustment and a normal 4% fall: no change in the number of shares
    b = bars([100, 96, 91, 90], prevs=[100, 100, 91.2, 91])
    assert share_events(b) == []


def test_only_changes_after_the_purchase_count_and_they_multiply():
    # a 1:2 split on day 1 (1000 -> 500) and a 1:5 split on day 3 (510 -> 102)
    ev = share_events(bars([1000, 505, 510, 102], prevs=[1000, 500, 505, 102]))
    assert [e.factor for e in ev] == [2, 5]
    factor, later = since(ev, D0)
    assert factor == 10 and len(later) == 2
    factor, later = since(ev, D0 + timedelta(days=2))
    assert factor == 5 and len(later) == 1


def test_wording():
    assert describe(10) == "10 shares for every 1 held"
    assert describe(0.1) == "1 share for every 10 held"


def test_corporate_action_wordings():
    from financial_dashboard.portfolio.splits import share_change

    assert share_change("Bonus 2:1") == 3
    assert share_change("Bonus 3:2") == 2.5
    assert (
        share_change("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Re 1/- Per Share")
        == 10
    )
    assert (
        share_change("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share")
        == 5
    )
    assert share_change("Demerger") == 1.0
    assert share_change("Rights 2:5 @ Premium Rs 1.17/-") == 1.0
    assert share_change("Scheme Of Arrangement - Bonus Ncrps 4:1") == 1.0  # preference shares
    assert share_change("Interim Dividend - Rs 5 Per Share") is None


def test_the_record_settles_what_the_prices_suggest():
    from financial_dashboard.portfolio.splits import ShareEvent, resolve

    d1, d2, d3, d4 = (D0 + timedelta(days=i) for i in (1, 2, 3, 4))
    events = [ShareEvent(d1, 4.0), ShareEvent(d2, 3.0), ShareEvent(d3, 2.0)]
    actions = {
        d1: ["Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share"],
        d2: ["Demerger"],
        d4: ["Bonus 1:1"],
    }
    got = [(r.day, r.factor, r.confirmed) for r in resolve(events, actions)]
    assert got == [
        (d1, 5.0, True),  # prices said 4 on a big day; the record says 5
        (d3, 2.0, False),  # nothing on record: kept, unconfirmed
        (d4, 2.0, True),  # on record, missed by the prices
    ]  # d2, the demerger, is dropped: the share count did not change
