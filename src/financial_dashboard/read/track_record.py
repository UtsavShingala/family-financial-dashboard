"""The rule replay's results for the pages: the latest run, and a plain verdict per warning.

With tens of thousands of cases even a fraction of a point beats the shuffle test, so a verdict
needs a meaningful size too: "small edge" from a 10% lift (and better than random), "clear edge"
from 25% with the whole range above the base rate and the edge holding in 2020-23 and 2024-26
alike. Below that, a warning describes the stock but does not foretell it.
"""

from sqlalchemy import select

from financial_dashboard.db.models import ReplayRun
from financial_dashboard.db.session import session

MAIN_WINDOW = 60  # about three months
SMALL_LIFT, CLEAR_LIFT = 1.10, 1.25


def _verdict(main: dict, early: dict | None, late: dict | None) -> str:
    if not main.get("enough"):
        return "not enough cases"
    lift = main.get("lift") or 0
    holds = all(
        p
        and p.get("hit_rate") is not None
        and p.get("base_rate") is not None
        and p["hit_rate"] > p["base_rate"]
        for p in (early, late)
    )
    if lift >= CLEAR_LIFT and (main.get("low") or 0) > (main.get("base_rate") or 1) and holds:
        return "clear edge"
    if lift >= SMALL_LIFT and main.get("beats_random"):
        return "small edge" if holds else "small edge, not in both periods"
    return "no useful edge"


def latest() -> dict | None:
    with session() as s:
        run = s.scalars(select(ReplayRun).order_by(ReplayRun.id.desc()).limit(1)).first()
        if run is None:
            return None
        params, rows, ran_at, version = run.params, run.results, run.ran_at, run.code_version

    def find(rule, window, outcome, period):
        return next(
            (
                r
                for r in rows
                if (r["rule"], r["window"], r["outcome"], r["period"])
                == (rule, window, outcome, period)
            ),
            None,
        )

    summary = {}
    for rule in dict.fromkeys(r["rule"] for r in rows):
        tone = next(r["tone"] for r in rows if r["rule"] == rule)
        outcome = "trailed" if tone == "caution" else "beat"
        main = find(rule, MAIN_WINDOW, outcome, "all")
        if main is None:
            continue
        early, late = (
            find(rule, MAIN_WINDOW, outcome, "2020-23"),
            find(rule, MAIN_WINDOW, outcome, "2024-26"),
        )
        fell = find(rule, MAIN_WINDOW, "fell", "all") if tone == "caution" else None
        summary[rule] = {
            "label": main["label"],
            "tone": tone,
            "outcome": outcome,
            "window": MAIN_WINDOW,
            "verdict": _verdict(main, early, late),
            "main": main,
            "early": early,
            "late": late,
            "fell": fell,
        }
    return {
        "ran_at": ran_at.isoformat(),
        "code_version": version,
        "params": params,
        "summary": summary,
        "rows": rows,
    }
