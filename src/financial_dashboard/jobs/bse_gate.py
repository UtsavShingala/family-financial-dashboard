"""BSE cool-down: after BSE refuses this machine, ask it at most once a day until it answers.

BSE's API has refused this machine since 23 Sep 2026 (403) and its download site since 19 Nov.
Every refused visit counts against us, and the jobs kept trying several times a day (each
scheduler start ran the repair job, which tried twice). Now the first BSE job of a day is the
day's one test. If BSE refuses, every other BSE job that day is skipped quietly (a skip is not
a failure, so the status banner stays for real problems), and tomorrow's first job tests again.
When a test succeeds the cool-down ends by itself.

State lives in data/bse_cooldown.json: {"refused_since": "YYYY-MM-DD", "tested_on": "YYYY-MM-DD"}.
"""

import json
import logging
from collections.abc import Callable
from datetime import date
from typing import Any

import httpx

from financial_dashboard.core.settings import settings
from financial_dashboard.core.time import today_ist

log = logging.getLogger(__name__)

BSE_HOSTS = ("bseindia.com",)


def _path():
    return settings.data_dir / "bse_cooldown.json"


def _load() -> dict:
    try:
        return json.loads(_path().read_text(encoding="utf-8")) if _path().exists() else {}
    except (OSError, ValueError):
        return {}


def _save(state: dict) -> None:
    _path().parent.mkdir(parents=True, exist_ok=True)
    _path().write_text(json.dumps(state), encoding="utf-8")


def decide(state: dict, today: date) -> str:
    """Pure: 'go' (no cool-down), 'test' (the day's one try), or 'skip'."""
    if not state.get("refused_since"):
        return "go"
    return "skip" if state.get("tested_on") == today.isoformat() else "test"


def is_refusal(exc: BaseException) -> bool:
    """A BSE refusal: 403/401 from a BSE host, or retries exhausted against one."""
    if isinstance(exc, httpx.HTTPStatusError):
        host = exc.request.url.host if exc.request is not None else ""
        return exc.response.status_code in (401, 403) and any(h in host for h in BSE_HOSTS)
    text = str(exc)
    if text.startswith("BSE answered nothing"):  # the figures job's own refusal message
        return True
    return any(h in text for h in BSE_HOSTS) and ("403" in text or "failed after retries" in text)


def allowed(today: date | None = None) -> bool:
    """For a BSE step inside a bigger job (the nightly repair): may it ask BSE now?"""
    today = today or today_ist()
    state = _load()
    verdict = decide(state, today)
    if verdict == "test":
        state["tested_on"] = today.isoformat()
        _save(state)
    return verdict != "skip"


def record(ok: bool, today: date | None = None) -> None:
    today = today or today_ist()
    state = _load()
    if ok:
        if state.get("refused_since"):
            log.info(
                "BSE answered again; cool-down over (refused since %s)", state["refused_since"]
            )
        _save({})
    else:
        state.setdefault("refused_since", today.isoformat())
        state["tested_on"] = today.isoformat()
        _save(state)


def guarded(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Wrap a whole BSE job for the scheduler."""

    def run(*args: Any, **kwargs: Any) -> Any:
        today = today_ist()
        if not allowed(today):
            since = _load().get("refused_since")
            return {"skipped": f"BSE cool-down: refused since {since}, tested today"}
        try:
            result = fn(*args, **kwargs)
        except Exception as e:
            if not is_refusal(e):
                raise  # a real failure, not BSE saying no
            record(False, today)
            # an expected answer during a block: noted, not a failed job, so the status banner
            # stays for problems that need someone to look
            since = _load().get("refused_since")
            return {"skipped": f"BSE still refusing (since {since}); next test tomorrow"}
        record(True, today)
        return result

    run.__name__ = getattr(fn, "__name__", "bse_job")
    return run
