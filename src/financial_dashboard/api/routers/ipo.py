"""IPOs: the calendar from NSE, and the family's applications."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from financial_dashboard.api.auth import require_user
from financial_dashboard.read import ipo

router = APIRouter(prefix="/api/ipo", tags=["ipo"], dependencies=[Depends(require_user)])


class ApplicationIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    series: str = Field(min_length=1, max_length=5)
    lots: int = Field(ge=1, le=10_000)
    price: float = Field(gt=0)
    applied_on: date
    owner: str | None = Field(default=None, max_length=40)
    note: str | None = Field(default=None, max_length=200)


class OutcomeIn(BaseModel):
    status: str = Field(max_length=14)
    allotted_shares: int | None = Field(default=None, ge=0)


@router.get("")
def get_ipos() -> dict:
    return ipo.page()


@router.post("/applications", status_code=201)
def add_application(body: ApplicationIn) -> dict:
    try:
        return {"id": ipo.add_application(**body.model_dump())}
    except ipo.IpoError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.put("/applications/{app_id}")
def set_outcome(app_id: int, body: OutcomeIn) -> dict:
    try:
        found = ipo.set_outcome(app_id, body.status, body.allotted_shares)
    except ipo.IpoError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    if not found:
        raise HTTPException(status_code=404, detail="no such application")
    return {"ok": True}


@router.delete("/applications/{app_id}")
def delete_application(app_id: int) -> dict:
    if not ipo.delete_application(app_id):
        raise HTTPException(status_code=404, detail="no such application")
    return {"ok": True}
