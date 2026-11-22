"""What the family holds. One row per purchase (a lot), so the average price stays derivable."""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from financial_dashboard.db.models.base import Base, utcnow


class Holding(Base):
    __tablename__ = "holding"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    isin: Mapped[str] = mapped_column(ForeignKey("instrument.isin"), index=True, nullable=False)
    # a plain tag ("Papa", "Utsav"), not a login: the portfolio is shared by the family
    owner: Mapped[str | None] = mapped_column(String(40))
    qty: Mapped[float] = mapped_column(Float, nullable=False)
    buy_price: Mapped[float] = mapped_column(Float, nullable=False)
    buy_date: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(200))
    # splits and bonuses up to this day are already in qty and buy_price: set when a purchase is
    # adjusted, and on import (a broker's export always shows today's shares)
    split_adjusted_to: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class Sale(Base):
    """One sale. It is matched against the purchases of the same company and owner, oldest first,
    which gives the profit realised and leaves the shares still held."""

    __tablename__ = "sale"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    isin: Mapped[str] = mapped_column(ForeignKey("instrument.isin"), index=True, nullable=False)
    owner: Mapped[str | None] = mapped_column(String(40))
    qty: Mapped[float] = mapped_column(Float, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    sold_on: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
