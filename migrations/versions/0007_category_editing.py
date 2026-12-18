"""categories in or out of spending; entry types set to a subcategory by id (D-058)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# TYPE_SUBCATEGORIES as it stood here, copied so this migration never changes with the code.
TYPE_SUBCATEGORIES = {
    "space_transfer_in": "Between own accounts / spaces",
    "space_transfer_out": "Between own accounts / spaces",
    "buy": "Buy",
    "sell": "Sell",
    "dividend": "Dividends",
    "interest": "Interest",
    "tax": "Taxes",
    "tax_adjustment": "Taxes",
    "tax_base": "Taxes",
    "fee": "Bank fees",
}


def upgrade() -> None:
    op.add_column(
        "category",
        sa.Column("in_spending", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        schema="core",
    )
    op.create_table(
        "type_subcategory",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("household_id", sa.BigInteger(), nullable=False),
        sa.Column("entry_type", sa.Text(), nullable=False),
        sa.Column("subcategory_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["core.household.id"],
            name=op.f("fk_type_subcategory_household_id_household"),
        ),
        sa.ForeignKeyConstraint(
            ["subcategory_id"],
            ["core.subcategory.id"],
            name=op.f("fk_type_subcategory_subcategory_id_subcategory"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_type_subcategory")),
        sa.UniqueConstraint(
            "household_id", "entry_type", name=op.f("uq_type_subcategory_household_id")
        ),
        schema="core",
    )
    # Lists seeded before this migration: the starter names are still where D-041 put them.
    op.execute(
        "UPDATE core.category SET in_spending = false"
        " WHERE name IN ('Income', 'Transfers', 'Investments')"
    )
    for entry_type, name in TYPE_SUBCATEGORIES.items():
        op.execute(
            sa.text(
                "INSERT INTO core.type_subcategory (household_id, entry_type, subcategory_id)"
                " SELECT household_id, :entry_type, id FROM core.subcategory WHERE name = :name"
            ).bindparams(entry_type=entry_type, name=name)
        )


def downgrade() -> None:
    op.drop_table("type_subcategory", schema="core")
    op.drop_column("category", "in_spending", schema="core")
