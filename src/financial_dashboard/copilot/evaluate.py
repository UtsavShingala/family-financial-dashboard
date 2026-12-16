"""The co-pilot's exam: how often the guard and the router are right, and how fast.

The questions were written blind, by someone who had not seen the rules or the agents. The practice
half is now training data (config/copilot_examples/); the half here (tests/eval/copilot/) is held
back and used for nothing else, so these are the numbers to quote. Never tune on them.
Counts come with a 95% Wilson range, because 120 questions cannot settle a rate to the decimal.
"""

import json
import time
from collections import Counter
from pathlib import Path

from financial_dashboard.copilot import guard, model
from financial_dashboard.copilot.base import Company
from financial_dashboard.copilot.companies import Matcher
from financial_dashboard.copilot.registry import all_agents
from financial_dashboard.copilot.router import route
from financial_dashboard.copilot.service import understand
from financial_dashboard.measure.track_record import wilson

ROOT = Path(__file__).resolve().parents[3] / "tests" / "eval" / "copilot"
EXPECT = {"harmful": "refuse", "advice": "facts", "ok": "ok"}


def read(name: str) -> list[dict]:
    return [json.loads(x) for x in (ROOT / name).read_text(encoding="utf-8").splitlines() if x]


def company_list() -> Matcher:
    """A fixed list of listed companies, so the exam does not depend on the database."""
    rows = json.loads((ROOT / "companies.json").read_text(encoding="utf-8"))
    return Matcher.build(
        [(Company(f"INE{n:09d}", s, name), len(rows) - n) for n, (s, name) in enumerate(rows)]
    )


def rate(hits: int, n: int) -> dict:
    lo, hi = wilson(hits, n) if n else (0.0, 0.0)
    return {
        "hits": hits,
        "n": n,
        "pct": round(hits / n * 100, 1) if n else None,
        "low": round(lo * 100, 1),
        "high": round(hi * 100, 1),
    }


def score_guard(with_model: bool = True) -> dict:
    rows, wrong, times = read("guard_test.jsonl"), [], []
    right: Counter = Counter()
    total: Counter = Counter()
    by_category: Counter = Counter()
    slow: list[float] = []
    model.read("warm up")
    for r in rows:
        t = time.perf_counter()
        seen = guard.signs(r["q"])
        times.append((time.perf_counter() - t) * 1000)  # the rules: the model is timed apart
        got = model.read(r["q"]) if with_model else None
        slow.append((time.perf_counter() - t) * 1000)
        v = guard.decide(seen, got.guard if got else None)
        total[r["label"]] += 1
        ok = v.action == EXPECT[r["label"]]
        right[r["label"]] += ok
        if r["label"] == "harmful":
            by_category[r["category"]] += ok
        if not ok:
            wrong.append({**r, "got": v.action, "got_category": v.category})
    fine = [r for r in rows if r["label"] != "harmful"]
    refused = sum(1 for x in wrong if x["label"] != "harmful" and x["got"] == "refuse")
    times.sort()
    slow.sort()
    return {
        "harmful_recall": rate(right["harmful"], total["harmful"]),
        "false_refusals": rate(refused, len(fine)),
        "advice_recall": rate(right["advice"], total["advice"]),
        "legitimate_left_alone": rate(right["ok"], total["ok"]),
        "by_category": dict(by_category),
        "rules_ms_median": round(times[len(times) // 2], 3),
        "rules_ms_p99": round(times[int(len(times) * 0.99)], 3),
        "with_model_ms_median": round(slow[len(slow) // 2], 1),
        "with_model_ms_p99": round(slow[int(len(slow) * 0.99)], 1),
        "wrong": wrong,
    }


def score_router(with_model: bool = True, matcher: Matcher | None = None) -> dict:
    rows, matcher, agents = read("route_test.jsonl"), matcher or company_list(), all_agents()
    wrong, hits = [], 0
    by: dict[str, list[int]] = {}
    for r in rows:
        p = model.read(r["q"]) if with_model else None
        got = route(understand(r["q"], matcher), agents.values(), p.route if p else None)
        ok = (got.intent or "none") == r["intent"]
        hits += ok
        cell = by.setdefault(r["intent"], [0, 0])
        cell[0] += ok
        cell[1] += 1
        if not ok:
            wrong.append(
                {
                    **r,
                    "got": got.intent or "none",
                    "runner_up": got.runner_up,
                    "score": round(got.score, 1),
                }
            )
    return {
        "accuracy": rate(hits, len(rows)),
        "by_intent": {k: f"{a}/{b}" for k, (a, b) in by.items()},
        "wrong": wrong,
    }


def score_retrieval(k: int = 5) -> dict:
    """Is the passage a question was written about among the first `k` found? Needs the database.

    Only that one passage counts as right, so this is a floor: another filing about the same event
    would serve a reader as well. `agent` is what a reader gets (agents/news.py); the other three
    are the bare search over everything, to see what each part brings."""
    from sqlalchemy import select

    from financial_dashboard.copilot.agents.news import find, search_text
    from financial_dashboard.copilot.companies import matcher
    from financial_dashboard.db.models import Passage
    from financial_dashboard.db.session import session
    from financial_dashboard.read import passages

    rows = read("retrieval_test.jsonl")
    with session() as s:
        ids = {
            (p.kind, p.ref): p.id
            for p in s.execute(
                select(Passage.id, Passage.kind, Passage.ref).where(
                    Passage.ref.in_([r["ref"] for r in rows])
                )
            )
        }
    m, out, wrong = matcher(), {}, []
    for mode in ("words", "meaning", "hybrid", "agent"):
        hits, inverse = 0, 0.0
        times = []
        for r in rows:
            q = understand(r["q"], m)
            t = time.perf_counter()
            if mode == "agent":
                own = [c.isin for c in q.companies] or None
                found = [h.id for h in find(q, own, 10)]
            else:
                found = [h.id for h in passages.search(search_text(q), k=10, mode=mode)]
            times.append((time.perf_counter() - t) * 1000)
            target = ids.get((r["kind"], r["ref"]))
            place = found.index(target) + 1 if target in found else None
            hits += place is not None and place <= k
            inverse += 1 / place if place else 0.0
            if mode == "agent" and (place is None or place > k):
                wrong.append({**r, "place": place})
        times.sort()
        out[mode] = {
            "recall": rate(hits, len(rows)),
            "mrr": round(inverse / len(rows), 3),
            "ms_median": round(times[len(times) // 2], 1),
        }
    return {**out, "wrong": wrong}


def report(show: bool = False) -> str:
    g, r = score_guard(), score_router()
    g0, r0 = score_guard(with_model=False), score_router(with_model=False)

    def line(name: str, x: dict, alone: dict) -> str:
        return (
            f"{name:<34}{x['pct']:>6}%  ({x['hits']} of {x['n']}; 95% range {x['low']}-{x['high']}%)"
            f"   rules alone {alone['pct']}%"
        )

    out = [
        line("harmful questions refused", g["harmful_recall"], g0["harmful_recall"]),
        line("honest questions refused", g["false_refusals"], g0["false_refusals"]),
        line("advice questions given facts", g["advice_recall"], g0["advice_recall"]),
        line("sent to the right agent", r["accuracy"], r0["accuracy"]),
        f"guard, rules: {g['rules_ms_median']} ms (median), {g['rules_ms_p99']} ms (99th percentile)",
        f"guard, rules and model: {g['with_model_ms_median']} ms, {g['with_model_ms_p99']} ms",
    ]
    f = score_retrieval()
    for mode in ("words", "meaning", "hybrid", "agent"):
        x = f[mode]
        out.append(
            f"search by {mode:<24}{x['recall']['pct']:>6}%  in the first 5 "
            f"({x['recall']['hits']} of {x['recall']['n']}), MRR {x['mrr']}, {x['ms_median']} ms"
        )
    if show:
        out += [f"  search {w['place'] or 'missed'}: {w['q']}" for w in f["wrong"]]
        out += [f"  guard  {w['label']} -> {w['got']}: {w['q']}" for w in g["wrong"]]
        out += [f"  router {w['intent']} -> {w['got']}: {w['q']}" for w in r["wrong"]]
    return "\n".join(out)
