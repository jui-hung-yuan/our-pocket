"""categories, subcategories, confirmations and category rules (D-041, D-049)

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "category",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("household_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["household_id"], ["core.household.id"], name=op.f("fk_category_household_id_household")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_category")),
        sa.UniqueConstraint("household_id", "name", name=op.f("uq_category_household_id")),
        schema="core",
    )
    op.create_table(
        "subcategory",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("household_id", sa.BigInteger(), nullable=False),
        sa.Column("category_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["category_id"], ["core.category.id"], name=op.f("fk_subcategory_category_id_category")
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["core.household.id"],
            name=op.f("fk_subcategory_household_id_household"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_subcategory")),
        sa.UniqueConstraint("household_id", "name", name=op.f("uq_subcategory_household_id")),
        schema="core",
    )
    op.create_table(
        "category_rule",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("household_id", sa.BigInteger(), nullable=False),
        sa.Column("word", sa.Text(), nullable=False),
        sa.Column("subcategory_id", sa.BigInteger(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('accepted', 'rejected')", name=op.f("ck_category_rule_status")
        ),
        sa.ForeignKeyConstraint(
            ["household_id"],
            ["core.household.id"],
            name=op.f("fk_category_rule_household_id_household"),
        ),
        sa.ForeignKeyConstraint(
            ["subcategory_id"],
            ["core.subcategory.id"],
            name=op.f("fk_category_rule_subcategory_id_subcategory"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_category_rule")),
        sa.UniqueConstraint("household_id", "word", name=op.f("uq_category_rule_household_id")),
        schema="core",
    )
    op.create_table(
        "confirmation",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("ledger_entry_id", sa.BigInteger(), nullable=False),
        sa.Column("subcategory_id", sa.BigInteger(), nullable=False),
        sa.Column("blind", sa.Boolean(), nullable=False),
        sa.Column("confirmed_by", sa.BigInteger(), nullable=True),
        sa.Column(
            "confirmed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by"], ["core.person.id"], name=op.f("fk_confirmation_confirmed_by_person")
        ),
        sa.ForeignKeyConstraint(
            ["ledger_entry_id"],
            ["core.ledger_entry.id"],
            name=op.f("fk_confirmation_ledger_entry_id_ledger_entry"),
        ),
        sa.ForeignKeyConstraint(
            ["subcategory_id"],
            ["core.subcategory.id"],
            name=op.f("fk_confirmation_subcategory_id_subcategory"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_confirmation")),
        sa.UniqueConstraint("ledger_entry_id", name=op.f("uq_confirmation_ledger_entry_id")),
        schema="core",
    )


def downgrade() -> None:
    op.drop_table("confirmation", schema="core")
    op.drop_table("category_rule", schema="core")
    op.drop_table("subcategory", schema="core")
    op.drop_table("category", schema="core")
