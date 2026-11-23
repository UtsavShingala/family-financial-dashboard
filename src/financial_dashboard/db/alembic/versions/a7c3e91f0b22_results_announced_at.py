"""results announced_at

Revision ID: a7c3e91f0b22
Revises: bd6530fc452c
Create Date: 2026-11-23 10:00:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7c3e91f0b22"
down_revision: str | None = "bd6530fc452c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "quarter_result", sa.Column("announced_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("quarter_result", "announced_at")
