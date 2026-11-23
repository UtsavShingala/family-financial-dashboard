from datetime import date, datetime

from financial_dashboard.collect.nse.events import parse_corporate_actions, parse_deals_csv
from financial_dashboard.collect.nse.results import (
    first_announced,
    latest_per_quarter,
    parse_list,
    parse_old_list,
)
from financial_dashboard.core.time import IST
from financial_dashboard.jobs.history import Pacer, choose_basis, filing_windows, months


def test_months_cut_at_both_ends():
    assert months(date(2024, 1, 15), date(2024, 3, 10)) == [
        (date(2024, 1, 15), date(2024, 1, 31)),
        (date(2024, 2, 1), date(2024, 2, 29)),
        (date(2024, 3, 1), date(2024, 3, 10)),
    ]


def test_filing_windows_put_the_weekend_with_monday():
    # Thu 1 Jan 2026 .. Tue 6 Jan
    assert filing_windows(date(2026, 1, 1), date(2026, 1, 6)) == [
        (date(2026, 1, 1), date(2026, 1, 1)),
        (date(2026, 1, 2), date(2026, 1, 2)),
        (date(2026, 1, 3), date(2026, 1, 5)),
        (date(2026, 1, 6), date(2026, 1, 6)),
    ]
    # a range ending on a Saturday keeps that Saturday
    assert filing_windows(date(2026, 1, 2), date(2026, 1, 3))[-1] == (
        date(2026, 1, 3),
        date(2026, 1, 3),
    )


def test_pacer_waits_twenty_to_twenty_five_seconds_after_the_first():
    waits: list[float] = []
    p = Pacer(sleep=waits.append)
    for _ in range(50):
        p.wait()
    assert p.asked == 50 and len(waits) == 49
    assert all(20 <= w <= 25 for w in waits)


def test_deals_csv():
    text = (
        '﻿"Date ","Symbol ","Security Name ","Client Name ","Buy / Sell ","Quantity Traded ",'
        '"Trade Price / Wght. Avg. Price ","Remarks "\n'
        '"01-JAN-2026","AGIIL","Agi Infra Limited","ARIHANT CAPITAL MARKETS LIMITED","BUY",'
        '"7,72,182","260.31","-"\n'
        '"","","","","","","",""\n'
    )
    rows = parse_deals_csv(text.lstrip("﻿"), "BULK")
    assert rows == [
        {
            "deal_type": "BULK",
            "date": "2026-01-01",
            "symbol": "AGIIL",
            "client_name": "ARIHANT CAPITAL MARKETS LIMITED",
            "buy_sell": "BUY",
            "qty": 772182.0,
            "price": 260.31,
            "remarks": "-",
        }
    ]


def test_corporate_actions_rows():
    rows = parse_corporate_actions(
        [
            {
                "symbol": "TCS",
                "isin": "INE467B01029",
                "comp": "TCS",
                "series": "EQ",
                "subject": " Interim Dividend - Rs 10 Per Share ",
                "exDate": "16-Jan-2024",
                "recDate": "-",
                "faceVal": "1",
            },
            {"symbol": "", "exDate": "16-Jan-2024"},
        ]
    )
    assert len(rows) == 1
    assert rows[0]["ex_date"] == rows[0]["record_date"] == "2024-01-16"
    assert rows[0]["subject"] == "Interim Dividend - Rs 10 Per Share"


def _old(to: str, basis: str, when: str | None, xbrl: str = "https://x/a.xml") -> dict:
    return {
        "toDate": to,
        "consolidated": basis,
        "cumulative": "Non-cumulative",
        "broadCastDate": when,
        "filingDate": "-",
        "xbrl": xbrl,
    }


def test_old_list_and_the_day_results_came_out():
    rows = [
        # TCS, March 2020: standalone on 16 Apr, consolidated only on 30 Apr
        _old("31-Mar-2020", "Consolidated", "30-Apr-2020 17:49:39", "https://x/c.xml"),
        _old("31-Mar-2020", "Non-Consolidated", "16-Apr-2020 20:24:12", "https://x/s.xml"),
        _old("31-Dec-2019", "Consolidated", "17-Jan-2020 16:10:00", "-"),  # no XBRL: date only
        dict(_old("31-Dec-2019", "Consolidated", "17-Jan-2020 16:10:00"), cumulative="Cumulative"),
    ]
    got = parse_old_list(rows)
    assert len(got) == 3
    first = first_announced(got)
    assert first[date(2020, 3, 31)] == datetime(2020, 4, 16, 20, 24, 12, tzinfo=IST)
    assert first[date(2019, 12, 31)].date() == date(2020, 1, 17)
    latest = latest_per_quarter(got)
    assert [(f["period_end"], f["basis"]) for f in latest] == [
        (date(2020, 3, 31), "consolidated"),
        (date(2020, 3, 31), "standalone"),
    ]


def test_a_revision_replaces_the_first_filing_across_months():
    # "09-Jan" sorts before "28-Dec" as text; the real times must decide
    rows = [
        {
            "type": "Integrated Filing- Financials",
            "qe_Date": "30-SEP-2025",
            "consolidated": "Consolidated",
            "xbrl": "https://x/first.xml",
            "broadcast_Date": "28-Dec-2025 10:00:00",
        },
        {
            "type": "Integrated Filing- Financials",
            "qe_Date": "30-SEP-2025",
            "consolidated": "Consolidated",
            "xbrl": "https://x/revised.xml",
            "broadcast_Date": "09-Jan-2026 10:00:00",
        },
    ]
    assert latest_per_quarter(parse_list(rows))[0]["xbrl"] == "https://x/revised.xml"


def test_basis_follows_what_is_stored_else_the_majority():
    f = [
        {"period_end": date(2020, 3, 31), "basis": "consolidated"},
        {"period_end": date(2020, 3, 31), "basis": "standalone"},
        {"period_end": date(2019, 12, 31), "basis": "standalone"},
    ]
    assert choose_basis(f, ["standalone", "standalone"]) == "standalone"
    assert choose_basis(f, []) == "consolidated"  # half the quarters have it
    assert choose_basis(f[2:], []) == "standalone"
