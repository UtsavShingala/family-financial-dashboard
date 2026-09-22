"""Who owns the company, and who was buying the market."""

from datetime import date

from financial_dashboard.collect.nse import flows as flows_collect
from financial_dashboard.collect.nse import shareholding
from financial_dashboard.portfolio.health import HoldingFacts, ownership
from financial_dashboard.portfolio.performance import Series


def facts(**kw) -> HoldingFacts:
    return HoldingFacts(series=Series([]), today=date(2026, 9, 22), **kw)


def codes(**kw) -> set[str]:
    return {o.code for o in ownership(facts(**kw))}


def test_promoters_cutting_their_stake_is_a_warning():
    out = ownership(facts(promoter_pct=52.0, promoter_prev_pct=58.0, promoter_quarter="Jun 2026"))
    assert [o.code for o in out] == ["promoters_selling"]
    assert "58.0% to 52.0%" in out[0].text and "Jun 2026" in out[0].text


def test_promoters_adding_to_their_stake_counts_in_its_favour():
    assert codes(promoter_pct=60.0, promoter_prev_pct=57.0) == {"promoters_buying"}


def test_a_small_change_is_not_news():
    assert codes(promoter_pct=57.5, promoter_prev_pct=58.0) == set()


def test_one_quarter_on_its_own_says_nothing():
    assert codes(promoter_pct=58.0) == set()


NSE_QUARTERS = [
    {"date": "30-JUN-2026", "pr_and_prgrp": "71.77", "public_val": "28.23", "employeeTrusts": "0"},
    {"date": "31-MAR-2026", "pr_and_prgrp": "71.70", "public_val": "28.30", "employeeTrusts": "0"},
    {"date": "bad date", "pr_and_prgrp": "70.00", "public_val": "30.00"},
    {"date": "31-DEC-2025", "pr_and_prgrp": "", "public_val": "28.40"},
]


def test_shareholding_quarters_are_parsed_and_bad_rows_left_out():
    rows = shareholding.parse(NSE_QUARTERS, "INE467B01029")
    assert [r["as_of"] for r in rows] == [date(2026, 3, 31), date(2026, 6, 30)]
    assert rows[-1]["promoter_pct"] == 71.77


def test_a_refiled_quarter_keeps_the_later_row():
    rows = shareholding.parse(
        [
            {"date": "30-JUN-2026", "pr_and_prgrp": "71.00", "public_val": "29.00"},
            {"date": "30-JUN-2026", "pr_and_prgrp": "71.77", "public_val": "28.23"},
        ],
        "INE467B01029",
    )
    assert len(rows) == 1 and rows[0]["promoter_pct"] == 71.77


FLOW_ROWS = [
    {
        "category": "DII",
        "date": "22-Sep-2026",
        "buyValue": "14,599.72",
        "sellValue": "10479.65",
        "netValue": "4120.07",
    },
    {
        "category": "FII/FPI",
        "date": "22-Sep-2026",
        "buyValue": "9845.81",
        "sellValue": "13655.8",
        "netValue": "-3809.99",
    },
    {
        "category": "Something else",
        "date": "22-Sep-2026",
        "buyValue": "1",
        "sellValue": "2",
        "netValue": "-1",
    },
]


def test_flows_are_parsed_into_the_two_categories():
    rows = flows_collect.parse(FLOW_ROWS)
    assert {r["category"] for r in rows} == {"FII", "DII"}
    fii = next(r for r in rows if r["category"] == "FII")
    assert fii["net_cr"] == -3809.99 and fii["date"] == date(2026, 9, 22)
    assert next(r for r in rows if r["category"] == "DII")["buy_cr"] == 14599.72


def test_a_missing_net_is_worked_out_from_the_two_sides():
    rows = flows_collect.parse(
        [
            {
                "category": "DII",
                "date": "22-Sep-2026",
                "buyValue": "100",
                "sellValue": "40",
                "netValue": None,
            }
        ]
    )
    assert rows[0]["net_cr"] == 60.0
