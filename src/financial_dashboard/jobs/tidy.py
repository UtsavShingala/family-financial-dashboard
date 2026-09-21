"""Nightly housekeeping: the database keeps the information, the disk keeps almost nothing.

What stays on disk, and why:
- data/backup   the nightly dumps (the backup job keeps the newest 7)
- data/raw      replies from the exchanges, for 7 days only: enough to re-run a collector that
                broke without asking the exchange again, then deleted
- data/eod      the NSE daily files, same 7 days; closed_days.txt (the holiday memory) is kept
- the holiday list, which is read back on every trading-day check
Filing PDFs are never stored (they are read in memory), so data/pdf, left from before, is removed.
"""

import logging
import shutil
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, update

from financial_dashboard.core.settings import settings
from financial_dashboard.db.models import Announcement, JobRun
from financial_dashboard.db.session import session

log = logging.getLogger(__name__)

FILE_DAYS = 7
JOB_RUN_DAYS = 90
KEEP_ALWAYS = ("closed_days.txt",)
KEEP_DIRS = (Path("raw") / "nse" / "holidays",)  # relative to data/


def stale_files(root: Path, now: float, days: int, keep_dirs: tuple[Path, ...] = ()) -> list[Path]:
    """Files under `root` last written more than `days` ago, minus anything that must stay."""
    if not root.exists():
        return []
    cutoff = now - days * 86_400
    keep = [root.parent / d for d in keep_dirs]
    out = []
    for p in root.rglob("*"):
        if not p.is_file() or p.name in KEEP_ALWAYS:
            continue
        if any(p.is_relative_to(k) for k in keep):
            continue
        if p.stat().st_mtime < cutoff:
            out.append(p)
    return out


def remove_empty_dirs(root: Path) -> None:
    if not root.exists():
        return
    for d in sorted((p for p in root.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
        if not any(d.iterdir()):
            d.rmdir()


def run() -> dict:
    data = settings.data_dir
    now = time.time()
    freed = 0

    legacy_pdf = data / "pdf"
    if legacy_pdf.exists():
        freed += sum(p.stat().st_size for p in legacy_pdf.rglob("*") if p.is_file())
        shutil.rmtree(legacy_pdf)

    removed = 0
    for folder in (data / "raw", data / "eod"):
        for p in stale_files(folder, now, FILE_DAYS, KEEP_DIRS):
            freed += p.stat().st_size
            p.unlink()
            removed += 1
        remove_empty_dirs(folder)

    with session() as s:
        # rows once pointed at the stored PDF; there is no stored PDF any more
        s.execute(
            update(Announcement).where(Announcement.pdf_path.is_not(None)).values(pdf_path=None)
        )
        cutoff = datetime.now(UTC) - timedelta(days=JOB_RUN_DAYS)
        runs = s.execute(delete(JobRun).where(JobRun.started_at < cutoff)).rowcount

    return {"files_removed": removed, "mb_freed": round(freed / 1e6, 1), "job_runs_removed": runs}
