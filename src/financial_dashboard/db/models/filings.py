"""Announcements and what we derived from them."""

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from financial_dashboard.db.models.base import Base, IngestedMixin


class Announcement(Base, IngestedMixin):
    __tablename__ = "announcement"
    __table_args__ = (
        Index("ix_ann_day_event", "filed_on", "event_type"),
        Index("ix_ann_isin_day", "isin", "filed_on"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(3), nullable=False)  # BSE | NSE
    exchange_ann_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    bse_scrip_cd: Mapped[str | None] = mapped_column(String(10), index=True)
    isin: Mapped[str | None] = mapped_column(String(12))
    filed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    filed_on: Mapped[date] = mapped_column(Date, nullable=False)
    in_market_hours: Mapped[bool] = mapped_column(Boolean, nullable=False)
    category_raw: Mapped[str | None] = mapped_column(String(120))
    subcategory_raw: Mapped[str | None] = mapped_column(String(200))
    category_norm: Mapped[str | None] = mapped_column(String(120))
    subcategory_norm: Mapped[str | None] = mapped_column(String(200))
    event_type: Mapped[str | None] = mapped_column(String(30))
    headline: Mapped[str | None] = mapped_column(Text)
    company_name: Mapped[str | None] = mapped_column(String(200))
    attachment: Mapped[str | None] = mapped_column(String(200))
    pdf_path: Mapped[str | None] = mapped_column(String(400))
    pdf_scanned: Mapped[bool | None] = mapped_column(Boolean)
    revision_of: Mapped[int | None] = mapped_column(ForeignKey("announcement.id"))
    raw_json: Mapped[dict] = mapped_column(JSON, nullable=False)


class AnnouncementExtract(Base):
    __tablename__ = "announcement_extract"

    announcement_id: Mapped[int] = mapped_column(ForeignKey("announcement.id"), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    value_cr: Mapped[float | None] = mapped_column(Float)
    amount: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(10))
    currency: Mapped[str | None] = mapped_column(String(3))
    evidence: Mapped[str | None] = mapped_column(Text)
    evidence_source: Mapped[str | None] = mapped_column(String(10))  # headline | pdf
    method: Mapped[str] = mapped_column(String(10), nullable=False)  # regex | llm | none
    model: Mapped[str | None] = mapped_column(String(80))
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # phase 2: what the model adds, and whether its quotes were found verbatim in the filing
    summary: Mapped[str | None] = mapped_column(String(300))
    counterparty: Mapped[str | None] = mapped_column(String(200))
    execution_period_months: Mapped[int | None] = mapped_column()
    is_repeat_customer: Mapped[bool | None] = mapped_column(Boolean)
    rating_action: Mapped[str | None] = mapped_column(String(12))
    confidence: Mapped[float | None] = mapped_column(Float)
    is_material_event: Mapped[bool | None] = mapped_column(Boolean)
    evidence_verified: Mapped[bool | None] = mapped_column(Boolean)
    needs_llm: Mapped[bool | None] = mapped_column(Boolean, index=True)
    llm_calls: Mapped[int | None] = mapped_column()
    prompt_version: Mapped[str | None] = mapped_column(String(10))


class AnnouncementScore(Base):
    __tablename__ = "announcement_score"

    announcement_id: Mapped[int] = mapped_column(ForeignKey("announcement.id"), primary_key=True)
    order_to_mcap: Mapped[float | None] = mapped_column(Float)
    mcap_cr_used: Mapped[float | None] = mapped_column(Float)
    tier: Mapped[str] = mapped_column(String(12), nullable=False)
    alertable: Mapped[bool] = mapped_column(Boolean, nullable=False)
    materiality: Mapped[float | None] = mapped_column(Float, index=True)
    event_weight: Mapped[float | None] = mapped_column(Float)
    weights_version: Mapped[int] = mapped_column(nullable=False, default=1)
    scored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EventOutcome(Base):
    """Forward returns per scored event, from the close before the reaction day. % units."""

    __tablename__ = "event_outcome"

    announcement_id: Mapped[int] = mapped_column(ForeignKey("announcement.id"), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    reaction_day: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    ref_day: Mapped[date] = mapped_column(Date, nullable=False)
    ref_close: Mapped[float] = mapped_column(Float, nullable=False)
    ret_1d: Mapped[float | None] = mapped_column(Float)
    ret_5d: Mapped[float | None] = mapped_column(Float)
    ret_20d: Mapped[float | None] = mapped_column(Float)
    mkt_1d: Mapped[float | None] = mapped_column(Float)
    mkt_5d: Mapped[float | None] = mapped_column(Float)
    mkt_20d: Mapped[float | None] = mapped_column(Float)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class JobRun(Base):
    """One row per scheduler job execution. The /health endpoint reads the latest per job."""

    __tablename__ = "job_run"
    __table_args__ = (Index("ix_job_started", "job", "started_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    job: Mapped[str] = mapped_column(String(40), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ok: Mapped[bool | None] = mapped_column(Boolean)
    rows: Mapped[int | None] = mapped_column()
    message: Mapped[str | None] = mapped_column(String(500))
