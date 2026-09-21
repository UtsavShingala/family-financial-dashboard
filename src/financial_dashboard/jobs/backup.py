"""Nightly database backup. A laptop that can crash needs a copy that is not the live database.

pg_dump in custom format (compressed) into data/backup, newest KEEP kept. If BACKUP_COPY_DIR is set
(an external drive, or a folder a sync client uploads), the dump is copied there too; that is the
copy that survives a dead disk. A dump that comes out suspiciously small fails the job loudly
instead of quietly replacing good backups with empty ones.
"""

import logging
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from financial_dashboard.core.settings import settings
from financial_dashboard.db.session import database_url

log = logging.getLogger(__name__)

KEEP = 7  # a week of nightly dumps
MIN_BYTES = 1_000_000  # the real database dumps to ~16 MB; under 1 MB means something is wrong
PG_ROOT = Path(r"C:\Program Files\PostgreSQL")


def find_pg_dump() -> Path:
    found = shutil.which("pg_dump")
    if found:
        return Path(found)
    versions = sorted(PG_ROOT.glob("*/bin/pg_dump.exe"), reverse=True) if PG_ROOT.exists() else []
    if not versions:
        raise FileNotFoundError("pg_dump not found on PATH or under C:\\Program Files\\PostgreSQL")
    return versions[0]


def libpq_uri(url: str) -> str:
    """pg_dump wants a plain libpq URI: drop SQLAlchemy's '+driver' suffix."""
    scheme, rest = url.split("://", 1)
    return f"{scheme.split('+', 1)[0]}://{rest}"


def prune(folder: Path, keep: int = KEEP) -> int:
    dumps = sorted(folder.glob("financial_dashboard_*.dump"), key=lambda p: p.stat().st_mtime)
    old = dumps[:-keep] if keep else dumps
    for p in old:
        p.unlink()
    return len(old)


def run() -> dict:
    url = database_url()
    if not url.startswith("postgresql"):
        return {"note": "not a Postgres database, nothing to dump"}
    folder = settings.data_dir / "backup"
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"financial_dashboard_{datetime.now():%Y%m%d_%H%M}.dump"

    done = subprocess.run(  # noqa: S603 - fixed executable, arguments built here, no shell
        [str(find_pg_dump()), f"--dbname={libpq_uri(url)}", "--format=custom", f"--file={out}"],
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    if done.returncode != 0:
        out.unlink(missing_ok=True)
        # stderr can echo the connection string; keep the password out of job_run and the log
        raise RuntimeError(f"pg_dump failed with exit code {done.returncode}")
    size = out.stat().st_size
    if size < MIN_BYTES:
        raise RuntimeError(f"backup is only {size:,} bytes, expected at least {MIN_BYTES:,}")

    copied = ""
    if settings.backup_copy_dir:
        target = Path(settings.backup_copy_dir)
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy2(out, target / out.name)
        prune(target)
        copied = str(target)
    removed = prune(folder)
    return {
        "file": out.name,
        "mb": round(size / 1e6, 1),
        "removed_old": removed,
        "second_copy": copied or "none (set BACKUP_COPY_DIR)",
    }
