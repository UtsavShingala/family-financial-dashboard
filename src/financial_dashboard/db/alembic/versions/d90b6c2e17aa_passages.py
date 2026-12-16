"""passages for the co-pilot's search

Revision ID: d90b6c2e17aa
Revises: c41d7e0a95f3
Create Date: 2026-12-16 10:00:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d90b6c2e17aa"
down_revision: str | None = "c41d7e0a95f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "passage",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column("ref", sa.String(length=700), nullable=False),
        sa.Column("isin", sa.String(length=12), nullable=True),
        sa.Column("symbol", sa.String(length=20), nullable=True),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("title", sa.String(length=600), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("href", sa.String(length=700), nullable=True),
        sa.Column("source", sa.String(length=60), nullable=False),
        sa.Column("vector", sa.LargeBinary(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kind", "ref", name="uq_passage"),
    )
    op.create_index("ix_passage_day", "passage", ["day"])
    op.create_index("ix_passage_isin_day", "passage", ["isin", "day"])
    if op.get_bind().dialect.name == "postgresql":
        # kept parsed: working it out for every candidate took up to a second a search
        op.execute(
            "ALTER TABLE passage ADD COLUMN words tsvector "
            "GENERATED ALWAYS AS (to_tsvector('english', body)) STORED"
        )
        op.execute("CREATE INDEX ix_passage_words ON passage USING gin (words)")


def downgrade() -> None:
    op.drop_table("passage")
