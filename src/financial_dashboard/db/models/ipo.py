"""IPOs: the issues NSE lists, and the family's applications to them."""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from financial_dashboard.db.models.base import Base, utcnow


class IpoIssue(Base):
    """One public issue as NSE lists it, refreshed while it is open."""

    __tablename__ = "ipo_issue"

    symbol: Mapped[str] = mapped_column(String(20), primary_key=True)
    series: Mapped[str] = mapped_column(String(5), primary_key=True)  # EQ, or SME
    company: Mapped[str] = mapped_column(String(200), nullable=False)
    issue_start: Mapped[date | None] = mapped_column(Date)
    issue_end: Mapped[date | None] = mapped_column(Date, index=True)
    price_low: Mapped[float | None] = mapped_column(Float)
    price_high: Mapped[float | None] = mapped_column(Float)
    lot_size: Mapped[int | None] = mapped_column(Integer)
    issue_shares: Mapped[float | None] = mapped_column(Float)
    registrar: Mapped[str | None] = mapped_column(String(120))
    subscribed_times: Mapped[float | None] = mapped_column(Float)
    retail_times: Mapped[float | None] = mapped_column(Float)
    qib_times: Mapped[float | None] = mapped_column(Float)
    nii_times: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(12), nullable=False)  # open | upcoming | closed
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class IpoApplication(Base):
    """An application by someone in the family. No bank or UPI details are kept: only what was
    applied for and what came of it."""

    __tablename__ = "ipo_application"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    series: Mapped[str] = mapped_column(String(5), nullable=False)
    owner: Mapped[str | None] = mapped_column(String(40))
    lots: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)  # the bid price (cut-off = top)
    applied_on: Mapped[date] = mapped_column(Date, nullable=False)
    # applied | allotted | not_allotted | withdrawn
    status: Mapped[str] = mapped_column(String(14), nullable=False, default="applied")
    allotted_shares: Mapped[int | None] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
