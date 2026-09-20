from datetime import date, datetime

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from financial_dashboard.db.copy import copy_all
from financial_dashboard.db.models import Announcement, Base, Instrument


def _ann(i: int, revision_of: int | None) -> Announcement:
    return Announcement(
        id=i,
        source="BSE",
        exchange_ann_id=f"n{i}",
        filed_at=datetime(2026, 9, 18, 11, 5),  # naive IST wall time, as SQLite holds it
        filed_on=date(2026, 9, 18),
        in_market_hours=True,
        revision_of=revision_of,
        raw_json={"k": i},
    )


def test_copy_is_complete_idempotent_and_keeps_forward_pointing_links(tmp_path):
    src_url = f"sqlite:///{(tmp_path / 'src.sqlite').as_posix()}"
    dst_url = f"sqlite:///{(tmp_path / 'dst.sqlite').as_posix()}"
    for url in (src_url, dst_url):
        Base.metadata.create_all(create_engine(url))
    with Session(create_engine(src_url)) as s:
        s.add(Instrument(isin="INE1", name="A Ltd"))
        s.add(_ann(2, None))  # the original has the HIGHER id, as with BSE's newest-first order
        s.flush()
        s.add(_ann(1, 2))
        s.commit()

    first = copy_all(src_url, dst_url, chunk=1)  # chunk=1 forces the link across batches
    again = copy_all(src_url, dst_url, chunk=1)
    assert first["announcement"] == {"source": 2, "target": 2} == again["announcement"]
    assert first["instrument"] == {"source": 1, "target": 1}
    with Session(create_engine(dst_url)) as d:
        assert d.scalar(select(Announcement.revision_of).where(Announcement.id == 1)) == 2
        assert d.scalar(select(Announcement.raw_json).where(Announcement.id == 2)) == {"k": 2}
