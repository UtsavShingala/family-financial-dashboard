"""Find a company by symbol, name, BSE code or ISIN."""

from sqlalchemy import case, func, or_, select

from financial_dashboard.db.models import Instrument
from financial_dashboard.db.session import session
from financial_dashboard.read.events import display_symbol


def search(q: str, limit: int = 20) -> list[dict]:
    q = (q or "").strip()
    if len(q) < 2:
        return []
    key = q.upper()
    like = f"%{key}%"
    rank = case(
        (func.upper(Instrument.nse_symbol) == key, 0),
        (func.upper(Instrument.bse_symbol) == key, 0),
        (Instrument.bse_scrip_cd == key, 0),
        (Instrument.isin == key, 0),
        (func.upper(Instrument.nse_symbol).like(f"{key}%"), 1),
        (func.upper(Instrument.bse_symbol).like(f"{key}%"), 1),
        (func.upper(Instrument.name).like(f"{key}%"), 2),
        else_=3,
    )
    stmt = (
        select(Instrument)
        .where(
            or_(
                func.upper(Instrument.nse_symbol).like(like),
                func.upper(Instrument.bse_symbol).like(like),
                func.upper(Instrument.name).like(like),
                Instrument.bse_scrip_cd == key,
                Instrument.isin == key,
            )
        )
        .order_by(rank, Instrument.mcap_cr.desc().nulls_last())
        .limit(limit)
    )
    with session() as s:
        return [
            {
                "symbol": display_symbol(i),
                "name": i.name,
                "isin": i.isin,
                "group": i.bse_group,
                "is_sme": i.is_sme,
                "mcap_cr": i.mcap_cr,
                "has_prices": bool(i.nse_symbol),
            }
            for i in s.scalars(stmt)
        ]
