from datetime import date

import yaml

from financial_dashboard.core.settings import settings
from financial_dashboard.portfolio import importer as imp

CONFIG = yaml.safe_load((settings.config_dir / "brokers.yaml").read_text(encoding="utf-8"))
FIELDS = CONFIG["fields"]
KNOWN = {imp.norm_header(a) for names in FIELDS.values() for a in names}


def _mapping(headers, prefer=None):
    m = imp.guess_mapping(headers, FIELDS, prefer)
    return {f: headers[i] if i is not None else None for f, i in m.items()}


# account details above the table, several quantity columns, a preferred one
ZERODHA_LIKE = """Client ID,AB1234
Statement of holdings as on,22-11-2026

Symbol,ISIN,Sector,Quantity Available,Quantity Discrepant,Quantity Long Term,Average Price,Previous Closing Price
TATAPOWER,INE245A01021,Power,10,0,10,"412.50",398.2
IRFC,INE053F01010,Finance,250,0,0,118.4,121.0
"""

# semicolons, rupee signs, thousands separators, exchange prefixes and suffixes
SEMICOLON = """Scrip;Qty;Avg. Cost (Rs);Buy Date
NSE:TATAPOWER-EQ;10;₹ 1,412.50;15/03/2024
HDFCBANK BE;5;Rs. 1,600;2023-07-01
"""

# only company names, a sold-out row and a total line, like some full-service brokers
NAMES_ONLY = """Company Name,Net Qty,Avg Rate
Tata Power Company Ltd.,10,412.5
Indian Railway Finance Corporation Limited,0,30
Total,10,
"""


def test_the_header_is_found_below_the_account_details():
    headers, rows, line = imp.read_table(ZERODHA_LIKE, KNOWN)
    assert headers[0] == "Symbol" and line == 4
    assert len(rows) == 2


def test_the_preferred_column_wins_among_several_quantities():
    headers, _, _ = imp.read_table(ZERODHA_LIKE, KNOWN)
    m = _mapping(headers, {"qty": ["quantity available"], "price": ["average price"]})
    assert m["qty"] == "Quantity Available"
    assert m["price"] == "Average Price"
    assert m["isin"] == "ISIN" and m["symbol"] == "Symbol"


def test_semicolons_rupees_and_symbol_suffixes():
    headers, rows, line = imp.read_table(SEMICOLON, KNOWN)
    m = imp.guess_mapping(headers, FIELDS)
    parsed = imp.parse_rows(rows, m, line)
    assert [p.symbol for p in parsed] == ["TATAPOWER", "HDFCBANK"]
    assert parsed[0].price == 1412.5 and parsed[1].price == 1600
    assert parsed[0].buy_date == date(2024, 3, 15)
    assert parsed[1].buy_date == date(2023, 7, 1)


def test_total_lines_and_sold_rows_are_shown_but_skipped():
    headers, rows, line = imp.read_table(NAMES_ONLY, KNOWN)
    parsed = imp.parse_rows(rows, imp.guess_mapping(headers, FIELDS), line)
    assert [p.skip for p in parsed] == [False, True, True]
    assert parsed[1].problem.startswith("quantity is zero")
    assert parsed[2].problem == "a total line"


def test_numbers_in_the_shapes_brokers_use():
    assert imp.parse_number("₹ 1,23,456.75") == 123456.75
    assert imp.parse_number("(12.5)") == -12.5
    assert imp.parse_number("-") is None and imp.parse_number("") is None
    assert imp.parse_number("abc") is None


def test_symbols_lose_exchange_noise():
    assert imp.clean_symbol("NSE:TATAPOWER-EQ") == "TATAPOWER"
    assert imp.clean_symbol("bse:500400") == "500400"
    assert imp.clean_symbol("IRFC.NS") == "IRFC"
    assert imp.clean_symbol("BSE") == "BSE"  # the company called BSE keeps its name


def test_matching_order_isin_symbol_code_then_name():
    lk = imp.Lookup(
        isins={"INE245A01021", "INE053F01010", "INE040A01034"},
        nse={"TATAPOWER": "INE245A01021", "IRFC": "INE053F01010"},
        scrip={"500400": "INE245A01021"},
        names={imp.norm_name("Indian Railway Finance Corporation Limited"): "INE053F01010"},
    )
    assert imp.resolve(imp.ParsedRow(1, isin="INE040A01034", symbol="WRONG"), lk) == (
        "INE040A01034",
        "ISIN",
    )
    assert imp.resolve(imp.ParsedRow(1, symbol="TATAPOWER"), lk) == ("INE245A01021", "NSE symbol")
    assert imp.resolve(imp.ParsedRow(1, symbol="500400"), lk) == ("INE245A01021", "BSE code")
    assert imp.resolve(imp.ParsedRow(1, name="Indian Railway Finance Corpn. Ltd"), lk)[0] is None
    assert imp.resolve(imp.ParsedRow(1, name="INDIAN RAILWAY FINANCE CORPORATION LTD."), lk) == (
        "INE053F01010",
        "company name",
    )
    assert imp.resolve(imp.ParsedRow(1, symbol="NOPE"), lk) == (None, None)


def test_every_broker_has_a_key_and_a_label():
    keys = [b["key"] for b in CONFIG["brokers"]]
    assert len(keys) == len(set(keys)) >= 15
    assert {"sharekhan", "edelweiss", "other"} <= set(keys)


def test_an_exact_name_beats_a_prefix_of_another_field():
    m = _mapping(["Scrip Name", "Net Qty", "Avg Rate"])
    assert m["name"] == "Scrip Name" and m["symbol"] is None
    assert m["qty"] == "Net Qty" and m["price"] == "Avg Rate"
