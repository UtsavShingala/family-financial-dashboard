"""The latest Forecast lab run, for the page."""

from sqlalchemy import select

from financial_dashboard.db.models import ForecastRun
from financial_dashboard.db.session import session


def latest() -> dict | None:
    with session() as s:
        run = s.scalars(select(ForecastRun).order_by(ForecastRun.id.desc()).limit(1)).first()
        if run is None:
            return None
        return {
            "ran_at": run.ran_at.isoformat(),
            "code_version": run.code_version,
            "params": run.params,
            **run.results,
        }
