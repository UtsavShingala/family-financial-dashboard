import pytest

from financial_dashboard.normalise.sectors import NSE_SECTORS, load, parse, sector_of
from financial_dashboard.read.sectors import UNKNOWN, group


def test_the_file_on_disk_is_valid():
    entries = load()
    assert len(entries) >= 22
    assert {e.sector for e in entries.values()} <= NSE_SECTORS
    assert all(e.like for e in entries.values())  # every one says why


def test_a_misspelt_sector_or_a_repeat_is_refused():
    row = "{ isin: INE1, symbol: A, sector: %s, like: x }"
    with pytest.raises(ValueError, match="not an NSE sector"):
        parse(f"sectors:\n  - {row % 'Banks'}\n")
    with pytest.raises(ValueError, match="twice"):
        parse(f"sectors:\n  - {row % 'Power'}\n  - {row % 'Power'}\n")


def test_funds_are_not_companies():
    assert sector_of("INE467B01029", "TCS", "Information Technology") == "Information Technology"
    assert sector_of("INF204KB17I5", "Nippon India ETF Gold BeES", None) == "Gold"
    assert sector_of("INF204KB14I2", "Nippon India ETF Nifty 50 BeES", None) == "Index fund"


def test_grouping_by_sector():
    got = group(
        [
            {"symbol": "A", "sector": "Power", "value": 100.0},
            {"symbol": "B", "sector": None, "value": 600.0},
            {"symbol": "C", "sector": "Power", "value": 200.0},
            {"symbol": "D", "sector": "Realty", "value": None},  # no price: counted, worth nothing
        ]
    )
    assert [g["sector"] for g in got] == ["Power", "Realty", UNKNOWN]  # the unknown goes last
    assert got[0]["symbols"] == ["C", "A"] and got[0]["count"] == 2
    assert got[0]["weight_pct"] == pytest.approx(33.3) and got[1]["weight_pct"] == 0
