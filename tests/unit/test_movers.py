"""The pure parts of the movers leaderboard: which windows history allows, and sector medians."""

from datetime import date

from financial_dashboard.read import movers


def test_windows_marked_by_how_far_history_goes():
    w = {x["key"]: x["available"] for x in movers.windows(date(2025, 9, 16), date(2026, 9, 22))}
    assert w["1d"] and w["1m"] and w["1y"]  # a year of prices covers up to the 1-year window
    assert not w["2y"] and not w["5y"]


def test_windows_all_unavailable_without_prices():
    assert all(not x["available"] for x in movers.windows(None, None))


def _rows(industry: str, pcts: list[float]) -> list[dict]:
    return [{"industry": industry, "pct": p} for p in pcts]


def test_sector_uses_the_middle_stock_not_the_average():
    rows = _rows("Metals", [1.0, 2.0, 3.0, 400.0]) + _rows("Realty", [-5.0, -1.0, -3.0])
    out = {s["industry"]: s for s in movers._sectors(rows)}
    assert out["Metals"]["median_pct"] == 2.5  # the average would be 101.5
    assert out["Metals"]["up"] == 4
    assert out["Realty"]["median_pct"] == -3.0


def test_sector_needs_three_stocks_to_count():
    assert movers._sectors(_rows("Tiny", [10.0, 20.0])) == []


def test_sector_skips_companies_with_no_industry():
    assert movers._sectors([{"industry": None, "pct": 5.0}] * 4) == []
