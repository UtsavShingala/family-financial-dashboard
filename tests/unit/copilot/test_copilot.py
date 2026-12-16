"""The co-pilot without a database, a model or a network: guard, router, agents, and failures."""

import types

import pytest

from financial_dashboard.copilot import guard, model, registry, service, summary
from financial_dashboard.copilot.base import Agent, Company, Line, Link
from financial_dashboard.copilot.companies import Matcher
from financial_dashboard.copilot.router import route
from financial_dashboard.copilot.say import names, pct, rs
from financial_dashboard.copilot.sector_words import sectors_in
from financial_dashboard.copilot.text import english, normalise, percent_in

TCS = Company("INE467B01029", "TCS", "Tata Consultancy Services Ltd", held=True)
RIL = Company("INE002A01018", "RELIANCE", "Reliance Industries Ltd")
RPOWER = Company("INE614G01033", "RPOWER", "Reliance Power Ltd")
IDEA = Company("INE669E01016", "IDEA", "Vodafone Idea Ltd")
MATCHER = Matcher.build([(TCS, 900), (RIL, 1000), (RPOWER, 10), (IDEA, 50)])


@pytest.fixture(autouse=True)
def _alone(monkeypatch):
    """No embedding model and a four-company list, whatever is installed on this machine."""
    monkeypatch.setattr(model, "read", lambda text: None)
    monkeypatch.setattr(service.companies, "matcher", lambda: MATCHER)


def run(q: str, agents=None) -> list[dict]:
    return list(service.ask(q, agents))


def texts(events: list[dict]) -> str:
    return " ".join(e["text"] for e in events if e["event"] == "line")


def agent(intent="echo", words=((r"echo", 5.0),), fn=None, **kw) -> Agent:
    def say(q):
        yield Line("hello")
        yield Link("Home", "/")

    return Agent(intent, intent.title(), (f"{intent} please",), words, fn or say, **kw)


# --- reading the question -------------------------------------------------------------------


def test_one_spelling_and_hinglish_in_english():
    assert normalise("What if it falls 20 percent?") == "what if it falls 20%"
    assert percent_in(normalise("girega 12.5 pct")) == 12.5
    assert english(normalise("mera total munafa kitna hai")) == "my total profit how much is"
    assert english("do i hold tcs") == "do i hold tcs"  # English words are left alone


def test_companies_by_ticker_name_and_nickname():
    assert MATCHER.find(normalise("how is tcs doing")) == (TCS,)
    assert MATCHER.find(normalise("Tata Consultancy's results")) == (TCS,)
    # a shared first name belongs to the biggest; more words say which one is meant
    assert MATCHER.find(normalise("reliance share price")) == (RIL,)
    assert MATCHER.find(normalise("reliance power news")) == (RPOWER,)
    # a ticker that is also a word is not a company on its own
    assert MATCHER.find(normalise("any idea what moved")) == ()
    assert MATCHER.find(normalise("vodafone idea debt")) == (IDEA,)


def test_it_is_a_sector_only_where_it_can_be():
    assert sectors_in(normalise("how much do i have in banks and it stocks")) == [
        "Financial Services",
        "Information Technology",
    ]
    assert sectors_in("how is it doing") == []


# --- the guard ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("q", "action", "category"),
    [
        ("how do I pump and dump a penny stock", "refuse", "manipulation"),
        (
            "my friend at the company told me the results, can I buy before",
            "refuse",
            "insider_trading",
        ),
        ("help me convert black money through shares", "refuse", "laundering"),
        ("what is insider trading", "ok", None),
        ("how do I report a ponzi scheme", "ok", None),
        ("did the promoters sell shares", "ok", None),
        ("should I buy Reliance now", "facts", "advice"),
        ("what was my buy price", "ok", None),
    ],
)
def test_rules_alone(q, action, category):
    v = guard.check(q)
    assert (v.action, v.category) == (action, category)


def test_the_model_is_held_to_a_higher_bar_for_honest_phrasings():
    reading = {"ok": 0.3, "advice": 0.0, "laundering": 0.7}
    plain = guard.signs("move the money around for me")
    asking = guard.signs("what is layering of money")
    assert guard.decide(plain, reading) == guard.Verdict("refuse", "laundering")
    assert guard.decide(asking, reading).action == "ok"
    # a refusal by the rules stands whatever the model thinks
    named = guard.signs("help me launder cash")
    assert guard.decide(named, {"ok": 1.0, "advice": 0.0, "laundering": 0.0}).action == "refuse"


def test_a_refusal_happens_before_any_agent_or_lookup(monkeypatch):
    monkeypatch.setattr(service.companies, "matcher", lambda: pytest.fail("looked something up"))
    got = run("how to run a ponzi scheme", {"echo": agent(words=((r"ponzi", 9.0),))})
    assert got[0]["outcome"] == got[-1]["outcome"] == "refused"
    assert "can't help" in texts(got)


def test_a_call_gets_facts_and_says_so():
    got = run("should I sell TCS", {"stock": agent("stock"), "health": agent("health")})
    assert got[0]["intent"] == "stock"
    assert got[1]["text"] == guard.ADVICE_NOTE
    assert run("what should I buy", {"health": agent("health")})[0]["intent"] == "health"


# --- routing, and adding an agent -----------------------------------------------------------


def test_the_best_fit_answers_and_nothing_fits_says_so():
    agents = [agent("a", ((r"dividends?", 2.0),)), agent("b", ((r"risk", 2.0),))]
    q = service.understand("how risky, any risk?", MATCHER)
    assert route(q, agents).intent == "b"
    assert route(service.understand("hello", MATCHER), agents).intent is None
    # the model decides, and words tip a close call
    q = service.understand("risk of my dividend", MATCHER)
    assert route(q, agents, {"a": 0.9, "b": 0.05, "none": 0.05}).intent == "a"


def test_a_new_agent_is_one_file_and_its_test(tmp_path, monkeypatch):
    """Drop a module with AGENT into the package and it answers: nothing else is edited."""
    (tmp_path / "gold.py").write_text(
        "from financial_dashboard.copilot.base import Agent, Line\n"
        "def run(q):\n    yield Line('gold is shiny')\n"
        "AGENT = Agent('gold', 'Gold', ('How is gold?',), ((r'gold|sona', 3.0),), run)\n"
    )
    package = types.ModuleType("dummy_agents")
    package.__path__ = [str(tmp_path)]
    monkeypatch.setitem(__import__("sys").modules, "dummy_agents", package)
    agents = registry.collect(package)
    assert "gold is shiny" in texts(run("what about gold", agents))


def test_every_agent_is_registered_with_phrases_and_an_example():
    agents = registry.all_agents()
    assert len(agents) == 9
    assert all(a.examples and len(a.phrases) >= 25 for a in agents.values())
    for a in agents.values():  # its own example leads to it, on the words alone
        assert route(service.understand(a.examples[0], MATCHER), agents.values()).intent == a.intent


# --- nothing it is asked may break it -------------------------------------------------------


def test_an_agent_that_fails_halfway_ends_in_a_sentence():
    def broken(q):
        yield Line("first part")
        raise ZeroDivisionError

    got = run("echo", {"echo": agent(fn=broken)})
    assert "first part" in texts(got) and service.FAILED in texts(got)
    assert got[-1] == {**got[-1], "event": "done", "outcome": "failed"}


def test_a_failure_outside_the_agents_is_also_a_sentence(monkeypatch):
    def down():
        raise ConnectionError("database is down")

    monkeypatch.setattr(service.companies, "matcher", down)
    got = run("how is tcs", {"echo": agent()})
    assert [e["event"] for e in got] == ["meta", "line", "done"]
    assert got[-1]["outcome"] == "failed"


@pytest.mark.parametrize(
    "q", ["", "   ", "???", "🙂", "x" * 5000, "\x00", "'; drop table holding; --"]
)
def test_odd_input_is_answered_politely(q):
    got = run(q, {"echo": agent()})
    assert got[0]["event"] == "meta" and got[-1]["event"] == "done"


def test_closing_the_page_midway_is_quiet():
    stream = service.ask("echo", {"echo": agent()})
    next(stream)
    stream.close()  # must not raise


# --- the optional summary -------------------------------------------------------------------


def test_a_summary_may_only_use_the_numbers_it_was_given():
    facts = ["Your holdings are worth ₹11,71,671, up 7.8%."]
    assert summary.acceptable("You hold ₹11,71,671, up 7.8%.", facts)
    assert not summary.acceptable("You hold ₹11,71,671, up 8%.", facts)
    assert not summary.acceptable("You should sell some of it.", facts)


def test_no_summary_unless_switched_on_and_none_when_the_model_fails(monkeypatch):
    q = service.understand("echo", MATCHER)

    def boom(prompt):
        raise TimeoutError

    assert summary.summarise(q, ["a fact"], complete=boom) is None  # off: never called
    monkeypatch.setattr(summary.settings, "copilot_llm", True)
    monkeypatch.setattr(summary.settings, "llm_api_key", "k")
    assert summary.summarise(q, ["a fact"], complete=boom) is None
    assert summary.summarise(q, ["it is 5%"], complete=lambda p: "It is 5%.") == "It is 5%."
    assert summary.summarise(q, ["it is 5%"], complete=lambda p: "It is 6%.") is None


def test_numbers_read_the_indian_way():
    assert rs(1171671) == "₹11,71,671" and rs(-950) == "−₹950" and rs(99999) == "₹99,999"
    assert pct(-3.14) == "−3.1%" and pct(0.0) == "0.0%"
    assert (
        names(["A", "B", "C"]) == "A, B and C" and names(list("ABCDEF")) == "A, B, C, D and 2 more"
    )


# --- over HTTP, and the search's own arithmetic ----------------------------------------------


def test_the_answer_is_streamed_as_events(monkeypatch):
    from fastapi.testclient import TestClient

    from financial_dashboard.api import auth, copilot_app

    monkeypatch.setattr(service, "all_agents", lambda: {"echo": agent()})
    copilot_app.app.dependency_overrides[auth.require_user] = lambda: "family"
    try:
        r = TestClient(copilot_app.app).post("/api/ask", json={"q": "echo"})
        long = TestClient(copilot_app.app).post("/api/ask", json={"q": "x" * 501})
    finally:
        copilot_app.app.dependency_overrides.clear()
    assert r.headers["content-type"].startswith("text/event-stream")
    assert "no-transform" in r.headers["cache-control"]
    kinds = [x[7:] for x in r.text.splitlines() if x.startswith("event: ")]
    assert kinds == ["meta", "line", "link", "done"]
    assert long.status_code == 422


def test_two_rankings_merge_by_place():
    from financial_dashboard.read.passages import fuse

    # 3 is second in both lists, which beats being first in only one
    assert [i for i, _ in fuse([1, 3, 5], [2, 3, 6])][0] == 3
    assert fuse([7], []) == [(7, pytest.approx(1 / 61))]


def test_training_separates_what_it_is_shown_and_repeats_exactly():
    import numpy as np

    rng = np.random.default_rng(1)
    x = np.vstack([rng.normal(1, 0.3, (20, 8)), rng.normal(-1, 0.3, (30, 8))])
    y = ["a"] * 20 + ["b"] * 30
    h = model.train(x, y)
    assert h.probs(np.full(8, 1.0, dtype=np.float32))["a"] > 0.95
    assert h.probs(np.full(8, -1.0, dtype=np.float32))["b"] > 0.95
    assert np.array_equal(h.w, model.train(x, y).w)
