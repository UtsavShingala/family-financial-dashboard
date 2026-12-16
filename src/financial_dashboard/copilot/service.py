"""One question in, a stream of events out. Never raises.

Events, in order: one `meta` (what will answer), then `line` and `link` as the agent finds them,
then one `done`. An agent that fails, before or halfway, ends in a plain sentence instead of an
error; so does a question nothing fits.
"""

import logging
import re
import threading
import time
from collections.abc import Iterator, Mapping
from contextlib import asynccontextmanager

from financial_dashboard.copilot import companies, guard, model
from financial_dashboard.copilot.base import Agent, Line, Link, Question
from financial_dashboard.copilot.registry import all_agents
from financial_dashboard.copilot.router import route
from financial_dashboard.copilot.summary import summarise
from financial_dashboard.copilot.text import normalise
from financial_dashboard.read import passages

log = logging.getLogger(__name__)

MAX_CHARS = 500
FAILED = "Something went wrong while working that out. The page linked below has the same numbers."
_PAGE = {
    "health": Link("Portfolio", "/portfolio"),
    "risk": Link("Risk", "/risk"),
    "ahead": Link("Coming up", "/ahead"),
    "news": Link("Filings", "/filings"),
    "market": Link("Movers", "/movers"),
    "record": Link("Track record", "/track-record"),
}


@asynccontextmanager
async def warm_up(app):
    """For the API's start: load the model, the company names and the search vectors in the
    background, so the first question is as quick as the rest."""

    def load() -> None:
        try:
            model.read("warm up")
            companies.matcher()
            passages.search("order", k=1)
            for q in suggestions():  # the heavier sums are then ready for everyone
                for _ in ask(q):
                    pass
        except Exception:  # the first question will try again
            log.warning("copilot: warm-up failed", exc_info=True)

    threading.Thread(target=load, name="copilot-warm-up", daemon=True).start()
    yield


def event(kind: str, **data) -> dict:
    return {"event": kind, **data}


def _line(x: Line) -> dict:
    return event("line", text=x.text, item=x.item)


def _link(x: Link) -> dict:
    return event("link", label=x.label, href=x.href)


def understand(
    text: str, matcher: companies.Matcher | None = None, advice: bool = False
) -> Question:
    norm = normalise(text)
    return Question(text.strip(), norm, (matcher or companies.matcher()).find(norm), advice)


def suggestions(agents: Mapping[str, Agent] | None = None) -> list[str]:
    return [a.examples[0] for a in (agents or all_agents()).values()]


def ask(text: str, agents: Mapping[str, Agent] | None = None) -> Iterator[dict]:
    """The events for one question. `agents` is for tests; normally every registered one."""
    start = time.perf_counter()
    end: dict = {"intent": None, "outcome": "answered"}
    said_what = False
    try:
        for e in _answer(text, agents, end):
            said_what = said_what or e["event"] == "meta"
            yield e
    except Exception:
        log.exception("copilot: could not answer %r", text)
        end["outcome"] = "failed"
        if not said_what:
            yield event("meta", intent=None, title="Something went wrong", outcome="failed")
        yield _line(Line("Something went wrong on my side. Please ask again in a moment."))
    yield event("done", ms=round((time.perf_counter() - start) * 1000), **end)


def _answer(text: str, agents: Mapping[str, Agent] | None, end: dict) -> Iterator[dict]:
    agents = agents if agents is not None else all_agents()
    text = (text or "").strip()[:MAX_CHARS]
    if not re.search(r"\w", text):
        end["outcome"] = "empty"
        yield event("meta", intent=None, title="Ask a question", outcome="empty")
        yield _line(Line("Type a question about your stocks or the market."))
        return
    seen = guard.signs(text)  # before anything is looked up
    reading = model.read(text) if seen.verdict.action != "refuse" else None
    verdict = guard.decide(seen, reading.guard if reading else None)
    if verdict.action == "refuse":
        end["outcome"] = "refused"
        yield event("meta", intent=None, title="Not something I can help with", outcome="refused")
        yield _line(Line(guard.REFUSALS[verdict.category or "scams"]))
        yield _line(Line(guard.INSTEAD))
        return
    q = understand(text, advice=verdict.action == "facts")
    intent = route(q, agents.values(), reading.route if reading else None).intent
    if q.advice and intent in (None, "news", "market", "record"):
        # a call was asked for: the facts about the company, or about the portfolio
        intent = "stock" if q.companies else "health"
    if intent is None or intent not in agents:
        end["outcome"] = "unknown"
        yield event("meta", intent=None, title="I did not get that", outcome="unknown")
        yield _line(Line("I answer from this dashboard's own numbers. For example:"))
        for s in suggestions(agents):
            yield _line(Line(s, item=True))
        return
    agent, end["intent"] = agents[intent], intent
    yield event("meta", intent=intent, title=agent.title, outcome="answered")
    if q.advice and intent != "risk":  # "what if it falls 20%" asks for arithmetic, not a call
        yield _line(Line(guard.ADVICE_NOTE))
    said: list[str] = []
    try:
        for x in agent.run(q):
            if isinstance(x, Line):
                said.append(x.text)
                yield _line(x)
            else:
                yield _link(x)
    except Exception:  # one broken number must not break the conversation
        log.exception("copilot: %s failed on %r", intent, text)
        end["outcome"] = "failed"
        yield _line(Line(FAILED))
        yield _link(_PAGE.get(intent, Link("Home", "/")))
        return
    short = summarise(q, said)
    if short:
        yield event("summary", text=short)
