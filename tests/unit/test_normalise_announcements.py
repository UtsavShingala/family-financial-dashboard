from financial_dashboard.classify.stage1 import classify
from financial_dashboard.normalise.announcements import to_record

ROW = {
    "NEWSID": "abc",
    "SCRIP_CD": 544637,
    "DT_TM": "2026-09-18T11:05:00.0",
    "CATEGORYNAME": "Company Update",
    "SUBCATNAME": "Award of Order / Receipt of Order",
    "HEADLINE": " Intimation for receipt of order worth Rs. 161 crores ",
    "SLONGNAME": "Methodhub Software Ltd",
    "ATTACHMENTNAME": "x.pdf",
}


def test_to_record_classifies_and_flags_market_hours():
    rec = to_record(ROW, {"544637": "INE0XYZ01010"}, classify)
    assert rec["exchange_ann_id"] == "abc" and rec["isin"] == "INE0XYZ01010"
    assert rec["event_type"] == "ORDER_WIN" and rec["in_market_hours"] is True
    assert rec["filed_on"].isoformat() == "2026-09-18"
    assert rec["headline"].startswith("Intimation")
    assert rec["raw_json"] is ROW
