from datetime import date

from financial_dashboard.ipo import nse, timeline

# shapes taken from NSE's responses on 22 Nov 2026
LIST_ROW = {
    "companyName": "Mahanadi Coalfields Limited",
    "issueEndDate": "23-Nov-2026",
    "issuePrice": "Rs.129 to Rs.136",
    "issueSize": "493068045",
    "issueStartDate": "19-Nov-2026",
    "series": "EQ",
    "status": "Active",
    "symbol": "MAHACOAL",
    "noOfTime": 0.11439849037469058,
}
DETAIL = {
    "issueInfo": {
        "dataList": [
            {"title": "Issue Period", "value": "19-Nov-2026 to 23-Nov-2026"},
            {"title": "Price Range", "value": "Rs. 129 to Rs. 136 per Equity Share"},
            {"title": "Bid Lot", "value": "110 Equity Shares and in multiples thereof"},
            {"title": "Name of the Registrar", "value": "KFin Technologies Limited"},
        ]
    },
    "bidDetails": [
        {"category": "Qualified Institutional Buyers(QIBs)", "noOfTime": 0.011},
        {"category": "Non Institutional Investors", "noOfTime": 0.2},
        {"category": "Retail Individual Investors(RIIs)", "noOfTime": 0.31},
        {"category": "Total", "noOfTime": 0.12},
    ],
}


def test_a_list_row():
    (row,) = nse.parse_list([LIST_ROW], "open")
    assert row["symbol"] == "MAHACOAL" and row["series"] == "EQ"
    assert (row["price_low"], row["price_high"]) == (129, 136)
    assert row["issue_start"] == date(2026, 11, 19) and row["issue_end"] == date(2026, 11, 23)
    assert round(row["subscribed_times"], 2) == 0.11


def test_an_empty_upcoming_list_is_no_rows():
    assert nse.parse_list({}, "upcoming") == []


def test_the_issue_page():
    d = nse.parse_detail(DETAIL)
    assert d["lot_size"] == 110
    assert d["registrar"] == "KFin Technologies Limited"
    assert d["retail_times"] == 0.31 and d["qib_times"] == 0.011 and d["subscribed_times"] == 0.12


def test_price_bands():
    assert nse.price_band("Rs. 50 per Equity Share") == (50, 50)
    assert nse.price_band("Rs.1,050 to Rs.1,100") == (1050, 1100)
    assert nse.price_band(None) == (None, None)


def test_t_plus_three_skips_weekends_and_holidays():
    holiday = date(2026, 11, 24)  # say the Tuesday is a holiday

    def working(d):
        return d.weekday() < 5 and d != holiday

    t = timeline.expected(date(2026, 11, 23), working)  # closes Monday
    assert t["allotment"] == date(2026, 11, 25)  # Tue is a holiday: Wed
    assert t["listing"] == date(2026, 11, 27)  # Wed, Thu, Fri


def test_registrar_links():
    links = {"kfin": "https://k", "link intime": "https://m", "bigshare": "https://b"}
    assert timeline.registrar_link("KFin Technologies Limited", links) == "https://k"
    assert timeline.registrar_link("Link Intime India Private Ltd", links) == "https://m"
    assert timeline.registrar_link("Unknown RTA", links) is None
