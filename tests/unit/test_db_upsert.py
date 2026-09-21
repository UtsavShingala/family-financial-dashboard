from datetime import date

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from financial_dashboard.db.models import Base, Instrument
from financial_dashboard.db.session import upsert


def test_upsert_inserts_then_updates_on_sqlite():
    eng = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(eng)
    with Session(eng) as s:
        n = upsert(
            s,
            Instrument,
            [{"isin": "INE1", "name": "A Ltd", "bse_scrip_cd": "1", "mcap_cr": 10.0}],
            ["isin"],
        )
        assert n == 1
        upsert(
            s,
            Instrument,
            [
                {
                    "isin": "INE1",
                    "name": "A Ltd",
                    "bse_scrip_cd": "1",
                    "mcap_cr": 12.5,
                    "mcap_as_of": date(2026, 9, 18),
                }
            ],
            ["isin"],
        )
        s.commit()
        row = s.scalar(select(Instrument).where(Instrument.isin == "INE1"))
        assert row is not None and row.mcap_cr == 12.5 and row.mcap_as_of == date(2026, 9, 18)
        assert s.scalar(select(Instrument.isin).where(Instrument.isin == "INE1")) == "INE1"


def test_a_key_repeated_in_one_batch_is_saved_once_with_the_last_values():
    """NSE once listed a board meeting twice in one reply; Postgres rejects that statement."""
    from financial_dashboard.db.models import BoardMeeting

    eng = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(eng)
    day = date(2026, 9, 25)
    row = {"symbol": "ABC", "isin": "INE1", "company": "ABC Ltd", "meeting_date": day}
    with Session(eng) as s:
        n = upsert(
            s,
            BoardMeeting,
            [
                {**row, "purpose": "Financial Results", "description": "first"},
                {**row, "purpose": "Financial Results", "description": "second"},
                {**row, "purpose": "Fund Raising", "description": "other"},
            ],
            ["symbol", "meeting_date", "purpose"],
        )
        s.commit()
        assert n == 2
        got = dict(s.execute(select(BoardMeeting.purpose, BoardMeeting.description)).all())
        assert got == {"Financial Results": "second", "Fund Raising": "other"}
