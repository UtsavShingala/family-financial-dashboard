"""Latest outcome per job and the data checks, for the CLI, /health and the Status page."""

import time
from datetime import UTC, datetime

from sqlalchemy import func, select

from financial_dashboard.db.models import JobRun
from financial_dashboard.db.session import session
from financial_dashboard.measure import doctor


def latest_runs() -> list[dict]:
    with session() as s:
        latest = (
            select(JobRun.job, func.max(JobRun.started_at).label("started_at"))
            .group_by(JobRun.job)
            .subquery()
        )
        rows = s.execute(
            select(JobRun)
            .join(latest, (JobRun.job == latest.c.job) & (JobRun.started_at == latest.c.started_at))
            .order_by(JobRun.job)
        ).scalars()
        return [
            {
                "job": r.job,
                "ok": r.ok,
                "rows": r.rows,
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                "message": r.message,
            }
            for r in rows
        ]


_STATUS_TTL_S = 120
_status_cache: tuple[float, dict] | None = None


def status() -> dict:
    """Data checks plus the last run of every job. Cached briefly: every page asks for it."""
    global _status_cache
    now = time.monotonic()
    if _status_cache and now - _status_cache[0] < _STATUS_TTL_S:
        return _status_cache[1]
    result = {
        **doctor.summary(doctor.run_checks()),
        "checked_at": datetime.now(UTC).isoformat(),
        "jobs": latest_runs(),
    }
    _status_cache = (now, result)
    return result
