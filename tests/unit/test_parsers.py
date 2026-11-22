from datetime import date

from financial_dashboard.collect.amfi.nav import parse as parse_amfi
from financial_dashboard.collect.news.rss import match, name_key
from financial_dashboard.collect.nse.eod import parse_delivery

AMFI_SAMPLE = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date

Open Ended Schemes(Children's Fund - Childrens' Fund)

Axis Mutual Fund

135762;INF846K01WO1;-;Axis Children's Fund;Direct Plan;Growth Option;29.8856;18-Sep-2026
135763;INF846K01WP8;INF846K01WQ6;Axis Children's Fund;Regular Plan;IDCW;27.1;18-Sep-2026
bad;line;here
"""

DELIV_SAMPLE = b"""SYMBOL, SERIES, DATE1, PREV_CLOSE, OPEN_PRICE, HIGH_PRICE, LOW_PRICE, LAST_PRICE, CLOSE_PRICE, AVG_PRICE, TTL_TRD_QNTY, TURNOVER_LACS, NO_OF_TRADES, DELIV_QTY, DELIV_PER
20MICRONS, EQ, 18-Sep-2026, 205.71, 207.77, 209.00, 204.62, 206.50, 208.28, 207.02, 45744, 94.70, 1711, 21567, 47.15
SGBJUN28, GB, 18-Sep-2026, 14930, 14935, 15200, 14851, 15151, 15168.14, 15100, 544, 81.97, 95, -, -
"""


def test_amfi_parse_by_header():
    rows = parse_amfi(AMFI_SAMPLE)
    assert len(rows) == 2
    r = rows[0]
    assert r["scheme_code"] == "135762" and r["nav"] == 29.8856 and r["date"] == "2026-09-18"
    assert (
        r["plan"] == "Direct Plan"
        and r["isin_growth"] == "INF846K01WO1"
        and r["isin_reinvest"] is None
    )


def test_delivery_parse_strips_and_filters():
    df = parse_delivery(DELIV_SAMPLE, date(2026, 9, 18))
    assert df.height == 1  # GB series dropped
    r = df.to_dicts()[0]
    assert (
        r["symbol"] == "20MICRONS"
        and r["vwap"] == 207.02
        and r["deliv_pct"] == 47.15
        and r["volume"] == 45744
    )


def test_news_name_matching():
    assert name_key("HMA Agro Industries Ltd") == "hma agro"
    names = {name_key("HMA Agro Industries Ltd"): "INE1", name_key("BEML Ltd"): "INE2"}
    symbols = {"BEML": "INE2", "HMAAGRO": "INE1"}
    items = [
        {"title": "HMA Agro shares jump 5% on export order"},
        {"title": "BEML bags Rs 5,400 crore order"},
        {"title": "Sensex ends flat"},
    ]
    out = match(items, names, symbols)
    assert out[0]["matched_isin"] == "INE1" and out[0]["matched_by"] == "name"
    assert out[1]["matched_isin"] == "INE2"
    assert out[2]["matched_isin"] is None


def test_nse_industry_list_maps_isin_to_industry_and_rejects_a_changed_layout():
    import pytest

    from financial_dashboard.collect.nse.industry import parse

    good = (
        "﻿Company Name,Industry,Symbol,Series,ISIN Code\n"
        "Waaree Energies Ltd.,Capital Goods,WAAREEENER,EQ,INE377N01017\n"
        "Blank Industry Ltd.,,BLANK,EQ,INE000000001\n"
    ).encode()
    assert parse(good) == {"INE377N01017": "Capital Goods"}
    with pytest.raises(ValueError):
        parse(b"Name,Sector\nX,Y\n")


def test_index_close_file_keeps_only_its_own_day():
    from datetime import date

    from financial_dashboard.collect.nse.index_close import parse

    data = (
        b"Index Name,Index Date,Open Index Value,High Index Value,Low Index Value,Closing Index Value,"
        b"Points Change,Change(%),Volume,Turnover (Rs. Cr.),P/E,P/B,Div Yield\n"
        b"Nifty 50,20-11-2026,25368,25808.8,25345.2,25800.6,286.3,1.12,428344270,42565.93,21.02,3.17,1.32\n"
        b"Nifty 500,20-11-2026,23750.8,24089.05,23722.75,24088.8,191.65,.8,2471465334,103750.8,22.5,3.37,1.19\n"
        b"Stale Index,19-11-2026,1,1,1,1,0,0,0,0,-,-,-\n"
    )
    rows = parse(data, date(2026, 11, 20))
    assert [r["index_name"] for r in rows] == ["Nifty 50", "Nifty 500"]
    assert rows[1]["close"] == 24088.8 and rows[1]["pe"] == 22.5 and rows[1]["div_yield"] == 1.19


def test_quarterly_results_list_and_xbrl():
    from datetime import date

    from financial_dashboard.collect.nse.results import parse_list, parse_xbrl, trailing

    rows = [
        {
            "type": "Integrated Filing- Financials",
            "qe_Date": "30-SEP-2026",
            "consolidated": "Consolidated",
            "xbrl": "https://x/a.xml",
            "broadcast_Date": "08-Oct-2026 10:08:10",
        },
        {
            "type": "Integrated Filing- Financials",
            "qe_Date": "30-SEP-2026",
            "consolidated": "Standalone",
            "xbrl": "https://x/b.xml",
            "broadcast_Date": "08-Oct-2026 10:07:48",
        },
        {
            "type": "Integrated Filing- Governance",
            "qe_Date": "30-SEP-2026",
            "xbrl": "https://x/g.xml",
        },
        {
            "type": "Integrated Filing- Financials",
            "qe_Date": "30-JUN-2026",
            "consolidated": "Consolidated",
            "xbrl": "https://x/null",
        },
    ]
    got = parse_list(rows)
    assert [(r["period_end"], r["basis"], r["xbrl"]) for r in got] == [
        (date(2026, 9, 30), "consolidated", "https://x/a.xml"),
        (date(2026, 9, 30), "standalone", "https://x/b.xml"),
    ]
    xml = (
        '<in-bse-fin:DateOfEndOfReportingPeriod contextRef="OneD">2024-12-31</in-bse-fin:DateOfEndOfReportingPeriod>'
        '<in-bse-fin:NatureOfReportStandaloneConsolidated contextRef="OneD">Consolidated</in-bse-fin:NatureOfReportStandaloneConsolidated>'
        '<in-bse-fin:ProfitLossForPeriod contextRef="OneD" unitRef="INR" decimals="-5">124440000000.00</in-bse-fin:ProfitLossForPeriod>'
        '<in-bse-fin:ProfitLossForPeriod contextRef="FourD" unitRef="INR">999.00</in-bse-fin:ProfitLossForPeriod>'
        '<in-bse-fin:RevenueFromOperations contextRef="OneD" unitRef="INR">639730000000.00</in-bse-fin:RevenueFromOperations>'
        '<in-bse-fin:BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations contextRef="OneD" unitRef="INRPerShare">34.21</in-bse-fin:BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations>'
    )
    q = parse_xbrl(xml)
    assert q == {
        "period_end": date(2024, 12, 31),
        "basis": "consolidated",
        "eps": 34.21,
        "profit_cr": 12444.0,  # the quarter's own figure, not the other context's
        "revenue_cr": 63973.0,
    }
    ends = [date(2024, 12, 31), date(2024, 9, 30), date(2024, 6, 30), date(2024, 3, 31)]
    quarters = [
        {"period_end": d, "eps": 10.0, "profit_cr": 100.0, "revenue_cr": 1000.0} for d in ends
    ]
    assert trailing(quarters) == {
        "eps": 40.0,
        "profit_cr": 400.0,
        "revenue_cr": 4000.0,
        "latest": ends[0],
    }
    assert trailing(quarters[:3]) is None  # three quarters are not a year
    gap = quarters[:3] + [
        {"period_end": date(2023, 12, 31), "eps": 10.0, "profit_cr": 1, "revenue_cr": 1}
    ]
    assert trailing(gap) is None  # a missing quarter would understate the year


def test_legacy_bhavcopy_gives_the_same_bar_shape():
    import io
    import zipfile
    from datetime import date

    import pytest

    from financial_dashboard.collect.nse.eod import parse_legacy_bhavcopy

    csv_text = (
        "SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN,\n"
        "TCS,EQ,3300,3350,3290,3340.5,3341,3310,1000,3340500,08-AUG-2022,500,INE467B01029,\n"
        "SOMEBOND,N1,100,100,100,100,100,100,1,100,08-AUG-2022,1,INE000000000,\n"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("cm08AUG2022bhav.csv", csv_text)
    rows = parse_legacy_bhavcopy(buf.getvalue(), date(2022, 8, 8)).to_dicts()
    assert [r["symbol"] for r in rows] == ["TCS"]  # equity series only
    r = rows[0]
    assert (r["close"], r["prev_close"], r["date"]) == (3340.5, 3310.0, date(2022, 8, 8))
    assert r["turnover_lacs"] == 33.405 and r["deliv_pct"] is None
    with pytest.raises(ValueError):
        parse_legacy_bhavcopy(buf.getvalue(), date(2022, 8, 9))  # the file is for another day
