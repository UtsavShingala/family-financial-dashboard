"""A company whose ISIN changes must not break the instrument refresh."""

from datetime import date

from financial_dashboard.db.models import Instrument
from financial_dashboard.normalise.instruments import release_moved_codes


class FakeSession:
    """Just enough session to drive release_moved_codes: it holds rows in memory."""

    def __init__(self, rows: list[Instrument]):
        self.rows = rows
        self.flushed = False

    def scalars(self, statement):  # the query is always "rows whose column is in these values"
        column = statement.whereclause.left.key
        wanted = set(statement.whereclause.right.value)
        return _Result([r for r in self.rows if getattr(r, column) in wanted])

    def flush(self):
        self.flushed = True


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


def instrument(isin: str, bse: str | None = None, nse: str | None = None) -> Instrument:
    return Instrument(isin=isin, name="TAAL Tech Ltd", bse_scrip_cd=bse, nse_symbol=nse)


NEW_ROW = [{"isin": "INE524T01029", "bse_scrip_cd": "539956", "nse_symbol": "TAALTECH"}]


def test_the_old_isin_lets_go_of_a_code_that_has_moved():
    old = instrument("INE524T01011", bse="539956", nse="TAALTECH")
    s = FakeSession([old])
    moved = release_moved_codes(s, NEW_ROW)
    assert old.bse_scrip_cd is None and old.nse_symbol is None
    assert {m[0] for m in moved} == {"bse_scrip_cd", "nse_symbol"}
    assert s.flushed


def test_the_old_row_itself_is_kept_because_prices_point_at_it():
    old = instrument("INE524T01011", bse="539956")
    s = FakeSession([old])
    release_moved_codes(s, NEW_ROW)
    assert old in s.rows and old.isin == "INE524T01011"


def test_a_company_keeping_its_own_code_is_left_alone():
    same = instrument("INE524T01029", bse="539956", nse="TAALTECH")
    s = FakeSession([same])
    assert release_moved_codes(s, NEW_ROW) == []
    assert same.bse_scrip_cd == "539956" and not s.flushed


def test_nothing_to_do_when_the_batch_has_no_codes():
    s = FakeSession([instrument("INE524T01011", bse="539956")])
    assert release_moved_codes(s, [{"isin": "INE0001", "bse_scrip_cd": None}]) == []


def test_build_rows_still_dates_the_market_cap():
    from financial_dashboard.normalise.instruments import build_rows

    rows, skipped = build_rows({}, {"INE524T01029": "TAALTECH"}, date(2026, 9, 23))
    assert skipped == 0 and rows[0]["nse_symbol"] == "TAALTECH"
