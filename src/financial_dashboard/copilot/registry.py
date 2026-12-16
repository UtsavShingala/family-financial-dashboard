"""Every module in agents/ that defines AGENT. A new file there is all it takes."""

import importlib
import pkgutil
from functools import cache
from types import ModuleType

from financial_dashboard.copilot import agents
from financial_dashboard.copilot.base import Agent


def collect(package: ModuleType) -> dict[str, Agent]:
    out: dict[str, Agent] = {}
    for m in sorted(pkgutil.iter_modules(package.__path__), key=lambda m: m.name):
        agent = getattr(importlib.import_module(f"{package.__name__}.{m.name}"), "AGENT", None)
        if agent is None:
            continue
        if agent.intent in out:
            raise ValueError(f"two agents answer {agent.intent!r}")
        out[agent.intent] = agent
    return out


@cache
def all_agents() -> dict[str, Agent]:
    return collect(agents)
