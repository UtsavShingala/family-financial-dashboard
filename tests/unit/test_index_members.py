"""Parsing NSE's index constituent lists, and validating the filter key."""

import pytest

from financial_dashboard.collect.nse import indices
from financial_dashboard.read import universe

CSV = (
    "Company Name,Industry,Symbol,Series,ISIN Code\r\n"
    "Reliance Industries Ltd.,Oil Gas & Consumable Fuels,RELIANCE,EQ,INE002A01018\r\n"
    "Infosys Ltd.,Information Technology, INFY ,EQ, INE009A01021 \r\n"
)


def test_parse_maps_isin_to_symbol_and_trims():
    assert indices.parse(CSV.encode("utf-8-sig")) == {
        "INE002A01018": "RELIANCE",
        "INE009A01021": "INFY",
    }


def test_parse_refuses_a_changed_file_rather_than_writing_nonsense():
    with pytest.raises(ValueError):
        indices.parse(b"Name,Ticker\r\nReliance,RELIANCE\r\n")


def test_parse_skips_rows_missing_either_column():
    data = "Company Name,Industry,Symbol,Series,ISIN Code\r\nSome Ltd.,X,,EQ,INE111A01011\r\n"
    assert indices.parse(data.encode()) == {}


def test_every_index_we_offer_has_a_file():
    assert all(f.endswith(".csv") for _label, f in indices.INDEXES.values())


@pytest.mark.parametrize("key", [None, "", "all", "nifty50", "smallcap250"])
def test_valid_filter_keys(key):
    assert universe.is_valid(key)


def test_unknown_filter_key_is_rejected():
    assert not universe.is_valid("nifty49")


def test_label_falls_back_to_all_listed():
    assert universe.label(None) == "All listed"
    assert universe.label("nifty50") == "Nifty 50"
