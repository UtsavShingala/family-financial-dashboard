"""Latest outcome per job, for the CLI and the /health endpoint."""

from sqlalchemy import func, select

from financial_dashboard.db.models import JobRun
from financial_dashboard.db.session import session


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
