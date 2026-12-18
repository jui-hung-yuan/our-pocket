"""Migration 0007 on a list seeded before it: the only place its backfill does anything."""

import pytest
from alembic import command
from sqlalchemy import text

from our_pocket.services.categories.starter_list import (
    NOT_IN_SPENDING,
    STARTER_LIST,
    TYPE_SUBCATEGORIES,
)

HOUSEHOLD = "Seeded before 0007"


def _seed_at_0006(connection) -> None:
    """The starter list as seeding wrote it before 0007: names only, no spending flag."""
    household_id = connection.execute(
        text("INSERT INTO core.household (name) VALUES (:name) RETURNING id"), {"name": HOUSEHOLD}
    ).scalar_one()
    for category_position, (category_name, names) in enumerate(STARTER_LIST):
        category_id = connection.execute(
            text(
                "INSERT INTO core.category (household_id, name, position)"
                " VALUES (:household, :name, :position) RETURNING id"
            ),
            {"household": household_id, "name": category_name, "position": category_position},
        ).scalar_one()
        for position, name in enumerate(names):
            connection.execute(
                text(
                    "INSERT INTO core.subcategory (household_id, category_id, name, position)"
                    " VALUES (:household, :category, :name, :position)"
                ),
                {
                    "household": household_id,
                    "category": category_id,
                    "name": name,
                    "position": position,
                },
            )


def _remove_seed(connection) -> None:
    """The seeded household gone again, so later tests start from an empty list."""
    household_id = connection.execute(
        text("SELECT id FROM core.household WHERE name = :name"), {"name": HOUSEHOLD}
    ).scalar_one_or_none()
    for table in ("type_subcategory", "subcategory", "category", "household"):
        column = "id" if table == "household" else "household_id"
        connection.execute(
            text(f"DELETE FROM core.{table} WHERE {column} = :id"), {"id": household_id}
        )


@pytest.mark.db
def test_0007_keeps_type_suggestions_and_spending_for_a_list_seeded_before_it(engine, migrations):
    """A wrong name in the migration's copy of TYPE_SUBCATEGORIES would set nothing, without
    an error: every buy, tax and transfer would lose its suggestion and stay out of the
    backlog too. Income left in spending would count salary as spending."""
    command.downgrade(migrations, "0006")
    try:
        with engine.begin() as connection:
            _seed_at_0006(connection)
        command.upgrade(migrations, "head")
        with engine.connect() as connection:
            set_to = dict(
                connection.execute(
                    text(
                        "SELECT t.entry_type, s.name FROM core.type_subcategory t"
                        " JOIN core.subcategory s ON s.id = t.subcategory_id"
                        " JOIN core.household h ON h.id = t.household_id WHERE h.name = :name"
                    ),
                    {"name": HOUSEHOLD},
                ).all()
            )
            out_of_spending = set(
                connection.execute(
                    text(
                        "SELECT c.name FROM core.category c JOIN core.household h"
                        " ON h.id = c.household_id WHERE h.name = :name AND NOT c.in_spending"
                    ),
                    {"name": HOUSEHOLD},
                ).scalars()
            )
        assert set_to == dict(TYPE_SUBCATEGORIES)
        assert out_of_spending == NOT_IN_SPENDING
    finally:
        command.upgrade(migrations, "head")
        with engine.begin() as connection:
            _remove_seed(connection)
