import os
import time

from financial_dashboard.jobs.backup import libpq_uri, prune


def test_the_sqlalchemy_driver_suffix_is_dropped_for_pg_dump():
    url = "postgresql+psycopg://user:secret@127.0.0.1:5432/financial_dashboard"
    assert libpq_uri(url) == "postgresql://user:secret@127.0.0.1:5432/financial_dashboard"
    assert libpq_uri("postgresql://u@h/db") == "postgresql://u@h/db"


def test_prune_keeps_the_newest_and_never_touches_other_files(tmp_path):
    now = time.time()
    for n in range(5):
        p = tmp_path / f"financial_dashboard_2026090{n}_2140.dump"
        p.write_bytes(b"x")
        os.utime(p, (now + n, now + n))
    other = tmp_path / "financial_dashboard_20260920.sqlite"
    other.write_bytes(b"keep me")

    assert prune(tmp_path, keep=2) == 3
    left = sorted(p.name for p in tmp_path.iterdir())
    assert left == [
        "financial_dashboard_20260903_2140.dump",
        "financial_dashboard_20260904_2140.dump",
        "financial_dashboard_20260920.sqlite",
    ]


def test_prune_does_nothing_when_there_are_fewer_than_the_limit(tmp_path):
    (tmp_path / "financial_dashboard_20260901_2140.dump").write_bytes(b"x")
    assert prune(tmp_path, keep=14) == 0
