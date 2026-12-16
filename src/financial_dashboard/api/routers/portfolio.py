"""The family's shared portfolio: read it, and add, change or remove a purchase."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from financial_dashboard.api.auth import require_user
from financial_dashboard.core.time import today_ist
from financial_dashboard.portfolio import holdings
from financial_dashboard.read import gold as read_gold
from financial_dashboard.read import importer as read_importer
from financial_dashboard.read import portfolio as read_portfolio
from financial_dashboard.read import risk as read_risk
from financial_dashboard.read import sectors as read_sectors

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


class SaleIn(BaseModel):
    isin: str = Field(min_length=12, max_length=12)
    qty: float = Field(gt=0)
    price: float = Field(gt=0)
    sold_on: date
    owner: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=200)


class AdjustIn(BaseModel):
    include_unconfirmed: bool = False


class DateIn(BaseModel):
    id: int
    buy_date: date | None = None


class PreviewIn(BaseModel):
    broker: str = Field(max_length=40)
    text: str = Field(max_length=2_000_000)  # a holdings export is a few KB
    mapping: dict[str, str | None] | None = None


class ImportRow(BaseModel):
    isin: str = Field(min_length=12, max_length=12)
    qty: float = Field(gt=0)
    buy_price: float = Field(gt=0)
    buy_date: date | None = None


class ImportIn(BaseModel):
    broker: str = Field(max_length=40)
    rows: list[ImportRow] = Field(min_length=1, max_length=2000)
    owner: str | None = Field(default=None, max_length=40)
    replace: bool = False
    headers: list[str] = Field(default_factory=list, max_length=200)
    mapping: dict[str, str | None] = Field(default_factory=dict)


class DatesIn(BaseModel):
    dates: list[DateIn] = Field(min_length=1, max_length=500)


@router.get("")
def get_portfolio(owner: str | None = None) -> dict:
    return read_portfolio.portfolio(owner=owner or None)


@router.get("/performance")
def get_performance(owner: str | None = None) -> dict:
    return read_portfolio.performance(owner=owner or None)


@router.get("/sectors")
def get_sectors(window: str = "1m", owner: str | None = None) -> dict:
    """The portfolio by sector, and how your part of each moved next to the sector itself."""
    return read_sectors.by_sector(window=window, owner=owner or None)


@router.get("/risk")
def get_risk(owner: str | None = None) -> dict:
    """How far each holding has fallen before, how it moves with the market and with the rest."""
    return read_risk.risk(owner=owner or None)


@router.get("/outlook")
def get_outlook(owner: str | None = None) -> dict:
    """How wide a year can be for today's holdings: reshuffled past days, not a forecast."""
    return read_risk.outlook(owner=owner or None)


@router.get("/gold")
def get_gold(owner: str | None = None) -> dict:
    """How gold moved on the days the holdings moved. Facts about the past."""
    return read_gold.beside_gold(owner=owner or None)


@router.post("/holdings", status_code=201)
def add_holding(body: NewLotIn) -> dict:
    try:
        return {"id": holdings.add(**body.model_dump())}
    except holdings.HoldingError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.get("/import/brokers")
def import_brokers() -> dict:
    return {"brokers": read_importer.brokers()}


@router.post("/import/preview")
def import_preview(body: PreviewIn) -> dict:
    """What a broker's CSV would import, row by row. Writes nothing."""
    try:
        return read_importer.preview(body.broker, body.text, body.mapping)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.post("/import")
def import_holdings(body: ImportIn) -> dict:
    """Save the rows the person confirmed on the preview, and remember the broker's columns."""
    lots = [holdings.NewLot(r.isin, r.qty, r.buy_price, r.buy_date) for r in body.rows]
    try:
        result = holdings.import_lots(
            lots,
            body.owner,
            body.replace,
            note=f"imported from {body.broker}",
            adjusted_to=today_ist(),
        )
    except holdings.HoldingError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    if body.headers and body.mapping:
        idx = {
            f: body.headers.index(h) if h in body.headers else None for f, h in body.mapping.items()
        }
        read_importer.remember(body.broker, body.headers, idx)
    return result


@router.post("/sales", status_code=201)
def add_sale(body: SaleIn) -> dict:
    try:
        return {"id": holdings.add_sale(**body.model_dump(), today=today_ist())}
    except holdings.HoldingError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.delete("/sales/{sale_id}")
def delete_sale(sale_id: int) -> dict:
    if not holdings.delete_sale(sale_id):
        raise HTTPException(status_code=404, detail="no such sale")
    return {"ok": True}


@router.post("/holdings/{holding_id}/adjust-splits")
def adjust_splits(holding_id: int, body: AdjustIn) -> dict:
    """Bring a purchase into today's share terms after splits or bonuses since it was bought.
    The split is worked out again here, never taken from the request."""
    plan = read_portfolio.split_plan(holding_id)
    if plan is None:
        raise HTTPException(status_code=422, detail="no split or bonus to adjust for")
    if not plan["confirmed"] and not body.include_unconfirmed:
        raise HTTPException(
            status_code=422,
            detail="this split is read from prices only; confirm it against the announcement",
        )
    try:
        holdings.apply_split(holding_id, plan["factor"], date.fromisoformat(plan["through"]))
    except holdings.HoldingError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"ok": True, **plan}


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
    try:
        found = holdings.delete(holding_id)
    except holdings.HoldingError as e:  # a recorded sale still needs this purchase
        raise HTTPException(status_code=422, detail=str(e)) from e
    if not found:
        raise HTTPException(status_code=404, detail="no such holding")
    return {"ok": True}
