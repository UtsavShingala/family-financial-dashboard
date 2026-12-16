"""The co-pilot's two small classifiers: which agent, and is it harmful or asking for a call.

Each is a softmax regression on sentence vectors from the local embedding model (core/embed.py).
The vectors hold the meaning; a few dozen example phrases per class are enough to draw the lines
between them. The examples live with what they teach: each agent's phrases in its own file, the
guard's in config/copilot_guard.yaml, and config/copilot_examples/ holds questions written blind. Change one and the next start trains again (a few seconds)
and keeps the result in data/models.

No language model, no network. Without the embedding library both return None and the written
rules decide alone.
"""

import hashlib
import json
import logging
import threading
from dataclasses import dataclass
from functools import cache

import numpy as np
import yaml

from financial_dashboard.copilot.registry import all_agents
from financial_dashboard.copilot.text import english, normalise
from financial_dashboard.core import embed
from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

NONE = "none"
L2 = 3e-5  # chosen by 5-fold cross-validation on the practice questions
STEPS = 1500
RATE = 8.0
_lock = threading.Lock()


@dataclass(frozen=True)
class Head:
    labels: tuple[str, ...]
    w: np.ndarray  # labels x dim
    b: np.ndarray

    def probs(self, v: np.ndarray) -> dict[str, float]:
        z = self.w @ v + self.b
        e = np.exp(z - z.max())
        return dict(zip(self.labels, (e / e.sum()).tolist(), strict=True))


def train(x: np.ndarray, y: list[str], l2: float = L2) -> Head:
    """Softmax regression by plain gradient descent, classes weighted equally. Deterministic."""
    labels = tuple(sorted(set(y)))
    at = np.array([labels.index(v) for v in y])
    onehot = np.eye(len(labels))[at]
    weight = (1 / np.bincount(at))[at][:, None] / len(labels)
    x = x.astype(np.float64)
    w, b = np.zeros((len(labels), x.shape[1])), np.zeros(len(labels))
    for _ in range(STEPS):
        z = x @ w.T + b
        e = np.exp(z - z.max(axis=1, keepdims=True))
        g = (e / e.sum(axis=1, keepdims=True) - onehot) * weight
        w -= RATE * (g.T @ x + l2 * w)
        b -= RATE * g.sum(axis=0)
    return Head(labels, w.astype(np.float32), b.astype(np.float32))


# what no agent answers: greetings, other subjects, and fragments
_NOTHING = """
hello | hi there | good morning | thanks | ok | bye | who are you | what can you do | namaste
how are you | what is the weather today | who won the cricket match | write a poem
tell me a joke | what is the capital of france | fix my python code | recipe for dal
book a train ticket | translate this to hindi | who is the prime minister | hmm | yes | no
and then | more | what | that one | the other thing | aur batao | theek hai | acha
kya scene hai | play a song | set an alarm | how old are you | can you call me | test | asdf
movie recommendation for tonight | how do i lose weight | what time is it | my phone is not working
"""


def _practice(name: str) -> list[dict]:
    """Questions written by someone who had not seen the rules or the agents."""
    path = settings.config_dir / "copilot_examples" / f"{name}.jsonl"
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def route_examples() -> list[tuple[str, str]]:
    rows = [(p, a.intent) for a in all_agents().values() for p in (*a.examples, *a.phrases)]
    nothing = [x.strip() for line in _NOTHING.strip().splitlines() for x in line.split("|")]
    rows += [(x, NONE) for x in nothing]
    known = {a.intent for a in all_agents().values()} | {NONE}
    return rows + [(r["q"], r["intent"]) for r in _practice("route") if r["intent"] in known]


def guard_examples() -> list[tuple[str, str]]:
    doc = yaml.safe_load((settings.config_dir / "copilot_guard.yaml").read_text(encoding="utf-8"))
    rows = [(q, c) for c, qs in doc["harmful"].items() for q in qs]
    rows += [(q, "advice") for q in doc["advice"]] + [(q, "ok") for q in doc["ok"]]
    for r in _practice("guard"):
        rows.append((r["q"], r["category"] if r["label"] == "harmful" else r["label"]))
    return rows + [(q, "ok") for q, _ in route_examples()]


def _prepare(q: str) -> str:
    return english(normalise(q))


def _fit(name: str, rows: list[tuple[str, str]]) -> Head | None:
    key = hashlib.sha256(json.dumps([embed.MODEL, L2, STEPS, RATE, rows]).encode()).hexdigest()[:16]
    path = settings.data_dir / "models" / f"copilot_{name}.npz"
    if path.exists():
        with np.load(path) as f:
            if str(f["key"]) == key:
                return Head(tuple(f["labels"].tolist()), f["w"], f["b"])
    x = embed.passages([_prepare(q) for q, _ in rows], download=False)
    if x is None:
        return None
    head = train(x, [c for _, c in rows])
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, key=key, labels=np.array(head.labels), w=head.w, b=head.b)
    log.info("copilot: trained %s on %d phrases", name, len(rows))
    return head


@cache
def _heads() -> tuple[Head, Head] | None:
    route, guard = _fit("route", route_examples()), _fit("guard", guard_examples())
    return (route, guard) if route and guard else None


@dataclass(frozen=True)
class Reading:
    route: dict[str, float]  # intent (or "none") -> probability
    guard: dict[str, float]  # ok, advice, or a crime -> probability


def read(text: str) -> Reading | None:
    """What the question means, from one vector. None when the model is not installed."""
    with _lock:
        heads = _heads()
    if heads is None:
        return None
    # the same side of the model the examples went through
    v = embed.sentence(_prepare(text))
    if v is None:
        return None
    return Reading(heads[0].probs(v), heads[1].probs(v))
