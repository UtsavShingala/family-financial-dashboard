"""The family's shared portfolio: read it, and add, change or remove a purchase."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from financial_dashboard.api.auth import require_user
from financial_dashboard.core.time import today_ist
from financial_dashboard.portfolio import holdings
from financial_dashboard.read import portfolio as read_portfolio
from financial_dashboard.read import risk as read_risk

router = APIRouter(
    prefix="/api/portfolio", tags=["portfolio"], dependencies=[Depends(require_user)]
)


class LotIn(BaseModel):
    qty: float = Field(gt=0)
    buy_price: float = Field(gt=0)
    buy_date: date | None = None
    owner: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=200)


class NewLotIn(LotIn):
    isin: str = Field(min_length=12, max_length=12)


class DateIn(BaseModel):
    id: int
    buy_date: date | None = None


class DatesIn(BaseModel):
    dates: list[DateIn] = Field(min_length=1, max_length=500)


@router.get("")
def get_portfolio(owner: str | None = None) -> dict:
    return read_portfolio.portfolio(owner=owner or None)


@router.get("/performance")
def get_performance(owner: str | None = None) -> dict:
    return read_portfolio.performance(owner=owner or None)


@router.get("/risk")
def get_risk(owner: str | None = None) -> dict:
    """How far each holding has fallen before, how it moves with the market and with the rest."""
    return read_risk.risk(owner=owner or None)


@router.get("/outlook")
def get_outlook(owner: str | None = None) -> dict:
    """How wide a year can be for today's holdings: reshuffled past days, not a forecast."""
    return read_risk.outlook(owner=owner or None)


@router.post("/holdings", status_code=201)
def add_holding(body: NewLotIn) -> dict:
    try:
        return {"id": holdings.add(**body.model_dump())}
    except holdings.HoldingError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.patch("/holdings/dates")
def set_buy_dates(body: DatesIn) -> dict:
    """Buy dates for many purchases at once, from the "Add buy dates" panel."""
    try:
        n = holdings.set_dates({d.id: d.buy_date for d in body.dates}, today_ist())
    except holdings.HoldingError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"updated": n}


@router.put("/holdings/{holding_id}")
def update_holding(holding_id: int, body: LotIn) -> dict:
    try:
        found = holdings.update(holding_id, **body.model_dump())
    except holdings.HoldingError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    if not found:
        raise HTTPException(status_code=404, detail="no such holding")
    return {"ok": True}


@router.delete("/holdings/{holding_id}")
def delete_holding(holding_id: int) -> dict:
    if not holdings.delete(holding_id):
        raise HTTPException(status_code=404, detail="no such holding")
    return {"ok": True}
