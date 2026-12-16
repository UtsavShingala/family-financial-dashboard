"""Which agent answers. Pure: the model's reading, when there is one, is handed in.

Each agent scores the question by its declared words. With the model, its probability for the
agent decides and the words tip close calls; without it the words decide alone, above a floor.
When nothing fits, the co-pilot says what it can answer instead of guessing."""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from financial_dashboard.copilot.base import Agent, Question

FLOOR = 1.0  # words alone
WORDS = 0.75  # how much one point of words counts next to the model's log-probability


@dataclass(frozen=True)
class Route:
    intent: str | None
    score: float
    runner_up: str | None = None


def route(q: Question, agents: Iterable[Agent], p: Mapping[str, float] | None = None) -> Route:
    agents = list(agents)
    if p is not None:
        # an agent the model was not trained on (a test's dummy) still competes on its words
        scored = {
            a.intent: math.log(p.get(a.intent, 0.0) + 1e-3) + WORDS * a.score(q) for a in agents
        }
        scored["none"] = math.log(p.get("none", 0.0) + 1e-3)
        order = sorted(scored, key=lambda k: (-scored[k], k))
        best = None if order[0] == "none" else order[0]
        second = next((k for k in order[1:] if k != "none"), None)
        return Route(best, scored[order[0]], second)
    ranked = sorted(((a.score(q), a.intent) for a in agents), key=lambda x: (-x[0], x[1]))
    if not ranked or ranked[0][0] < FLOOR:
        return Route(None, ranked[0][0] if ranked else 0.0)
    second = ranked[1][1] if len(ranked) > 1 and ranked[1][0] >= FLOOR else None
    return Route(ranked[0][1], ranked[0][0], second)
