"""What the co-pilot can search: one short passage per filing or news story."""

from datetime import date

from sqlalchemy import Date, Index, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from financial_dashboard.db.models.base import Base


class Passage(Base):
    """A filing the classifier kept, or a news story, in a few sentences. Facts and the
    exchange's own line, never a document: the PDF is a link away."""

    __tablename__ = "passage"
    __table_args__ = (
        UniqueConstraint("kind", "ref", name="uq_passage"),
        Index("ix_passage_isin_day", "isin", "day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(8), nullable=False)  # filing | news
    ref: Mapped[str] = mapped_column(String(700), nullable=False)  # announcement id, or the url
    isin: Mapped[str | None] = mapped_column(String(12))
    symbol: Mapped[str | None] = mapped_column(String(20))
    day: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(600), nullable=False)  # what a reader sees
    body: Mapped[str] = mapped_column(Text, nullable=False)  # what is searched
    href: Mapped[str | None] = mapped_column(String(700))
    source: Mapped[str] = mapped_column(String(60), nullable=False)
    vector: Mapped[bytes | None] = mapped_column(LargeBinary)  # 384 float16, unit length
