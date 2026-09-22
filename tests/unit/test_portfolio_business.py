"""The business rule: what the company earns, and what the market pays for it."""

from datetime import date

from financial_dashboard.portfolio.health import HoldingFacts, business
from financial_dashboard.portfolio.performance import Series


def facts(**kw) -> HoldingFacts:
    return HoldingFacts(series=Series([]), today=date(2026, 9, 22), **kw)


def codes(f: HoldingFacts) -> set[str]:
    return {o.code for o in business(f)}


def test_a_loss_making_company_is_flagged_and_valuation_is_not_asked():
    f = facts(eps=-3.5, pe=-12.0, roe=-8.0)
    assert codes(f) == {"loss_making"}  # a P/E on a loss means nothing


def test_dearer_than_its_industry():
    f = facts(eps=4.0, pe=53.0, industry="Construction", industry_pe=20.0, industry_n=12)
    assert "dear_vs_industry" in codes(f)


def test_cheaper_than_its_industry_is_a_good_sign():
    f = facts(eps=4.0, pe=10.0, industry="Construction", industry_pe=20.0, industry_n=12)
    assert "cheap_vs_industry" in codes(f)


def test_a_thin_industry_sample_falls_back_to_the_absolute_line():
    thin = facts(eps=1.0, pe=70.0, industry="Tiny", industry_pe=20.0, industry_n=2)
    assert "dear_price" in codes(thin)
    assert "dear_vs_industry" not in codes(thin)


def test_an_ordinary_price_says_nothing():
    assert codes(facts(eps=4.0, pe=22.0, industry="X", industry_pe=20.0, industry_n=12)) == set()


def test_returns_on_shareholders_money():
    assert "weak_returns" in codes(facts(eps=2.0, pe=20.0, roe=5.0))
    assert "strong_returns" in codes(facts(eps=2.0, pe=20.0, roe=24.0))


def test_returns_are_not_judged_when_there_is_no_profit():
    assert codes(facts(eps=-1.0, roe=-30.0)) == {"loss_making"}


def test_no_figures_means_no_observations():
    assert business(facts()) == []
