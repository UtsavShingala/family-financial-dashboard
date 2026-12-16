"""What an agent is, what it is given, and what it gives back."""

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Company:
    isin: str
    symbol: str
    name: str
    held: bool = False


@dataclass(frozen=True)
class Question:
    text: str  # as typed
    norm: str  # as the rules read it (text.normalise)
    companies: tuple[Company, ...] = ()
    advice: bool = False  # it asked for a call; the answer is facts only


@dataclass(frozen=True)
class Line:
    """One paragraph or list item. **bold** is the only markup."""

    text: str
    item: bool = False


@dataclass(frozen=True)
class Link:
    """Where the numbers came from: a page of the dashboard, or a filing."""

    label: str
    href: str


@dataclass(frozen=True)
class Agent:
    intent: str
    title: str  # what the page calls it
    examples: tuple[str, ...]  # shown as suggested questions
    words: tuple[tuple[str, float], ...]  # (regex on the normalised question, weight)
    run: Callable[[Question], Iterator[Line | Link]]
    phrases: tuple[str, ...] = ()  # other ways of asking: what the model learns from
    with_company: float = 0.0  # added to the score when the question names a company
    compiled: tuple[tuple[re.Pattern[str], float], ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        rx = tuple((re.compile(rf"\b(?:{w})(?!\w)"), n) for w, n in self.words)
        object.__setattr__(self, "compiled", rx)

    def score(self, q: Question) -> float:
        s = sum(n for rx, n in self.compiled if rx.search(q.norm))
        return s + (self.with_company if q.companies else 0.0)
