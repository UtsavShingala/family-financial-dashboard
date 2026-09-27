"""NSE filings: grouping by day, classifying NSE's subjects, and one filing from two exchanges."""

from datetime import date, datetime, timedelta

from financial_dashboard.classify.stage1 import classify_nse
from financial_dashboard.collect.nse.announcements import by_day
from financial_dashboard.core.time import IST, parse_nse_ts
from financial_dashboard.normalise.announcements import cross_duplicates, to_record_nse
from financial_dashboard.read.events import pdf_url

# shaped like a real row from 25 Sep 2026
ROW = {
    "an_dt": "25-Sep-2026 11:05:15",
    "attchmntFile": "https://nsearchives.nseindia.com/corporate/DBL_25092026110505_order.pdf",
    "attchmntText": "Dilip Buildcon Limited has informed the Exchange about receipt of an order",
    "desc": "Bagging/Receiving of orders/contracts",
    "seq_id": "106795116",
    "sm_isin": "INE917M01012",
    "sm_name": "Dilip Buildcon Limited",
    "symbol": "DBL",
}


def row(**kw):
    return ROW | kw


def test_nse_timestamps_are_ist():
    assert parse_nse_ts("25-Sep-2026 23:55:15") == datetime(2026, 9, 25, 23, 55, 15, tzinfo=IST)


def test_a_range_is_split_by_filing_day_and_repeats_dropped():
    rows = [
        row(),
        row(),  # NSE repeating itself
        row(seq_id="2", an_dt="24-Sep-2026 22:00:00"),
        row(seq_id=""),  # no id: cannot be deduplicated, so it is not kept
    ]
    days = by_day(rows)
    assert {d: len(r) for d, r in days.items()} == {date(2026, 9, 25): 1, date(2026, 9, 24): 1}


def test_nse_subjects_map_to_our_event_types():
    assert classify_nse(row()) == "ORDER_WIN"
    assert classify_nse(row(desc="Credit Rating- Revision")) == "CREDIT_RATING"
    assert classify_nse(row(desc="Outcome of Board Meeting")) == "BOARD_OUTCOME"
    assert classify_nse(row(desc="Trading Window")) is None


def test_giving_a_contract_is_not_winning_one():
    assert classify_nse(row(desc="Awarding of order(s)/contract(s)")) is None


def test_a_resignation_counts_only_when_it_is_the_cfo_ceo_or_md():
    cfo = "Resignation of Mr. Vijay Kumar Singhal as Chief Financial Officer"
    director = "Resignation of Mr. A as Independent Director"
    subject = "Resignation of Director/KMP/SMP"
    assert classify_nse(row(desc=subject, attchmntText=cfo)) == "KMP_EXIT"
    assert classify_nse(row(desc=subject, attchmntText=director)) is None


def test_an_nse_row_becomes_a_record():
    rec = to_record_nse(ROW, {"INE917M01012": "532941"}, classify_nse)
    assert rec["source"] == "NSE" and rec["exchange_ann_id"] == "NSE-106795116"
    assert rec["isin"] == "INE917M01012" and rec["bse_scrip_cd"] == "532941"
    assert rec["event_type"] == "ORDER_WIN" and rec["in_market_hours"] is True
    assert rec["filed_on"] == date(2026, 9, 25)
    assert rec["headline"].startswith("Dilip Buildcon") and rec["attachment"].startswith("https://")


def test_an_unknown_company_keeps_no_isin():
    assert to_record_nse(ROW, {}, classify_nse)["isin"] is None


def test_the_same_filing_from_the_other_exchange_is_a_duplicate():
    rec = to_record_nse(ROW, {"INE917M01012": "532941"}, classify_nse)
    at = rec["filed_at"]
    isin = "INE917M01012"
    assert cross_duplicates([rec], [(isin, "ORDER_WIN", at - timedelta(minutes=4))]) == {0}
    # too far apart, a different kind of filing, or another company: not the same filing
    assert cross_duplicates([rec], [(isin, "ORDER_WIN", at + timedelta(minutes=31))]) == set()
    assert cross_duplicates([rec], [(isin, "PRESS_RELEASE", at)]) == set()
    assert cross_duplicates([rec], [("INE000000000", "ORDER_WIN", at)]) == set()


def test_two_unclassified_copies_are_duplicates_too():
    rec = to_record_nse(row(desc="Trading Window"), {"INE917M01012": None}, classify_nse)
    assert cross_duplicates([rec], [("INE917M01012", None, rec["filed_at"])]) == {0}


def test_pdf_links_point_at_whichever_exchange_holds_the_file():
    assert pdf_url(ROW["attchmntFile"]) == ROW["attchmntFile"]
    assert pdf_url("abc.pdf") == ("https://www.bseindia.com/xml-data/corpfiling/AttachLive/abc.pdf")
    assert pdf_url(None) is None


def test_the_symbol_wins_over_nse_s_stale_pre_split_isin():
    stale = row(symbol="PERSISTENT", sm_isin="INE262H01013")
    rec = to_record_nse(
        stale, {"INE262H01021": "533179"}, classify_nse, {"PERSISTENT": "INE262H01021"}
    )
    assert rec["isin"] == "INE262H01021" and rec["bse_scrip_cd"] == "533179"
