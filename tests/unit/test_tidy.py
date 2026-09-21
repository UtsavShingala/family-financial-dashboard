import os
from pathlib import Path

from financial_dashboard.jobs.tidy import remove_empty_dirs, stale_files

DAY = 86_400
NOW = 1_800_000_000.0


def touch(path: Path, days_old: float) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    t = NOW - days_old * DAY
    os.utime(path, (t, t))
    return path


def test_only_files_older_than_the_limit_are_picked(tmp_path):
    raw = tmp_path / "raw"
    old = touch(raw / "bse" / "announcements" / "2026-09-01.json", 20)
    touch(raw / "bse" / "announcements" / "2026-09-20.json", 1)
    assert stale_files(raw, NOW, 7) == [old]


def test_the_holiday_list_and_the_closed_days_memory_are_never_picked(tmp_path):
    raw = tmp_path / "raw"
    eod = tmp_path / "eod"
    touch(raw / "nse" / "holidays" / "2026.json", 200)
    touch(eod / "closed_days.txt", 200)
    old_csv = touch(eod / "delivery" / "2026-08-01.csv", 50)
    keep = (Path("raw") / "nse" / "holidays",)
    assert stale_files(raw, NOW, 7, keep) == []
    assert stale_files(eod, NOW, 7, keep) == [old_csv]


def test_a_missing_folder_gives_nothing(tmp_path):
    assert stale_files(tmp_path / "nope", NOW, 7) == []


def test_emptied_folders_are_removed_but_the_root_stays(tmp_path):
    root = tmp_path / "raw"
    (root / "a" / "b").mkdir(parents=True)
    touch(root / "c" / "keep.json", 0)
    remove_empty_dirs(root)
    assert root.exists()
    assert not (root / "a").exists()
    assert (root / "c" / "keep.json").exists()
