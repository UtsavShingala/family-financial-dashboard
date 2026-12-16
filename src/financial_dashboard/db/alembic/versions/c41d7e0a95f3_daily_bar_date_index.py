"""index daily_bar by date

Every page that asks "what did the market do on this day" was scanning 4 million rows: the
primary key starts with the symbol, so a query by date alone could not use it.

Revision ID: c41d7e0a95f3
Revises: a7c3e91f0b22
Create Date: 2026-12-16 09:00:00.000000+00:00

"""

from collections.abc import Sequence

from alembic import op

revision: str = "c41d7e0a95f3"
down_revision: str | None = "a7c3e91f0b22"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_daily_bar_date", "daily_bar", ["date"])


def downgrade() -> None:
    op.drop_index("ix_daily_bar_date", table_name="daily_bar")
