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
