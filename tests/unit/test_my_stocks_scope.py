from financial_dashboard.api.routers import data


def _fake(monkeypatch, index_isins, index_symbols):
    monkeypatch.setattr(data.home, "held", lambda: ({"INE1", "INE2"}, {"AAA", "BBB"}))
    monkeypatch.setattr(data.universe, "is_valid", lambda key: True)
    monkeypatch.setattr(data.universe, "isins", lambda key: index_isins)
    monkeypatch.setattr(data.universe, "symbols", lambda key: index_symbols)


def test_everything_when_neither_filter_is_on(monkeypatch):
    _fake(monkeypatch, None, None)
    assert data._scope(None, mine=False) == (None, None)


def test_my_stocks_alone_is_the_holdings(monkeypatch):
    _fake(monkeypatch, None, None)
    assert data._scope(None, mine=True) == ({"INE1", "INE2"}, {"AAA", "BBB"})


def test_my_stocks_inside_an_index_is_the_overlap(monkeypatch):
    _fake(monkeypatch, {"INE2", "INE9"}, {"BBB", "ZZZ"})
    assert data._scope("nifty50", mine=True) == ({"INE2"}, {"BBB"})
