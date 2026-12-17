"""mixed counterparties (D-056)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mixed_counterparty",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("household_id", sa.BigInteger(), nullable=False),
        sa.Column("counterparty_key", sa.Text(), nullable=False),
        sa.Column(
            "marked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["core.household.id"],
            name=op.f("fk_mixed_counterparty_household_id_household"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mixed_counterparty")),
        sa.UniqueConstraint(
            "household_id", "counterparty_key", name=op.f("uq_mixed_counterparty_household_id")
        ),
        schema="core",
    )


def downgrade() -> None:
    op.drop_table("mixed_counterparty", schema="core")
