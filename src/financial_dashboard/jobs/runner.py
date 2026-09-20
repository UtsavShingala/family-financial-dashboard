"""Run a job function and record the outcome in job_run. Every scheduled job goes through here."""

import logging
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from financial_dashboard.db.models import JobRun
from financial_dashboard.db.session import session

log = logging.getLogger(__name__)


def run_job(name: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    started = datetime.now(UTC)
    with session() as s:
        jr = JobRun(job=name, started_at=started)
        s.add(jr)
        s.flush()
        job_id = jr.id
    try:
        result = fn(*args, **kwargs)
        rows = _rows(result)
        ok, msg = True, _summary(result)
    except Exception as exc:
        result, rows, ok = None, None, False
        msg = f"{exc.__class__.__name__}: {exc}"[:500]
        log.error("job %s failed\n%s", name, traceback.format_exc())
    with session() as s:
        jr = s.get(JobRun, job_id)
        if jr:
            jr.finished_at = datetime.now(UTC)
            jr.ok = ok
            jr.rows = rows
            jr.message = msg
    log.info("job %s: %s %s", name, "ok" if ok else "FAILED", msg)
    return result


def _rows(result: Any) -> int | None:
    if isinstance(result, dict):
        for k in ("upserted", "rows", "bars", "items", "filings"):
            if isinstance(result.get(k), int):
                return result[k]
    if isinstance(result, list):
        return len(result)
    if isinstance(result, int):
        return result
    return None


def _summary(result: Any) -> str:
    if isinstance(result, dict):
        return ", ".join(f"{k}={v}" for k, v in result.items() if not isinstance(v, list | dict))[
            :500
        ]
    return ""
