"""APScheduler 3.x wiring. Cadences from config/schedules.yaml; every job runs through run_job."""

import logging
from collections.abc import Callable
from datetime import timedelta

import yaml
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from financial_dashboard.core.settings import settings
from financial_dashboard.core.time import IST, now_ist
from financial_dashboard.jobs import backup, bse_gate, collect, passages, pipeline, reconcile, tidy
from financial_dashboard.jobs.runner import run_job
from financial_dashboard.measure import doctor, outcomes

log = logging.getLogger(__name__)

JOBS: dict[str, Callable[[], object]] = {
    "nse_sweep": pipeline.nse_sweep,
    "bse_sweep": bse_gate.guarded(pipeline.sweep),
    "reconcile": reconcile.run,
    "outcomes": outcomes.compute,
    "backup": backup.run,
    "doctor": doctor.run,
    "tidy": tidy.run,
    "instruments": collect.collect_instruments,
    "industries": collect.collect_industries,
    "index_members": collect.collect_index_members,
    "bse_eod": bse_gate.guarded(collect.collect_bse_eod),
    "flows": collect.collect_flows,
    "shareholding": collect.collect_shareholding,
    "fundamentals": bse_gate.guarded(collect.collect_fundamentals),
    "fundamentals_wide": bse_gate.guarded(collect.collect_fundamentals_wide),
    "eod": collect.collect_eod,
    "holidays": collect.collect_holidays,
    "board_meetings": collect.collect_board_meetings,
    "corporate_actions": collect.collect_corporate_actions,
    "index_closes": collect.collect_index_closes,
    "results": collect.collect_results,
    "expected_moves": collect.collect_expected_moves,
    "deals": collect.collect_deals,
    "amfi": collect.collect_amfi,
    "rss": collect.collect_rss,
    "passages": passages.build,
}

STARTUP_RECONCILE_DELAY = timedelta(seconds=20)


def load_schedule() -> dict[str, dict]:
    doc = yaml.safe_load((settings.config_dir / "schedules.yaml").read_text(encoding="utf-8"))
    jobs = doc.get("jobs") or {}
    unknown = {name: spec["job"] for name, spec in jobs.items() if spec["job"] not in JOBS}
    if unknown:
        raise ValueError(f"schedules.yaml names unknown jobs: {unknown}")
    return jobs


def build() -> BlockingScheduler:
    sched = BlockingScheduler(
        timezone=IST, job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 120}
    )
    for name, spec in load_schedule().items():
        sched.add_job(
            run_job,
            CronTrigger.from_crontab(spec["cron"], timezone=IST),
            args=[spec["job"], JOBS[spec["job"]]],
            id=name,
            name=name,
        )
        log.info("scheduled %-20s %-18s %s", name, spec["job"], spec["cron"])
    # catch up on whatever was missed while the PC was off
    sched.add_job(
        run_job,
        DateTrigger(run_date=now_ist() + STARTUP_RECONCILE_DELAY, timezone=IST),
        args=["reconcile", reconcile.run],
        id="reconcile_startup",
        name="reconcile_startup",
    )
    return sched


def main() -> None:
    sched = build()
    log.info("scheduler started; %d jobs", len(sched.get_jobs()))
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("scheduler stopped")
