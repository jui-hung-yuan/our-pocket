"""CategoryService: the starter list (D-041) and finding a subcategory by name."""

import pytest

from our_pocket.services.categorisation import (
    STARTER_LIST,
    CategoryService,
    HouseholdNotFound,
    SubcategoryNotFound,
)


def test_subcategory_names_are_unique_in_the_starter_list():
    """Subcategories are found by name alone, so two with one name would be one."""
    names = [name for _, subcategories in STARTER_LIST for name in subcategories]
    assert len(names) == len(set(names))


@pytest.mark.db
def test_starter_list_is_seeded_in_order(conn, tr_account):
    added = CategoryService(conn).add_starter_list()
    tree = CategoryService(conn).tree()
    assert added == len(STARTER_LIST) + sum(len(s) for _, s in STARTER_LIST)
    assert [node.name for node in tree] == [name for name, _ in STARTER_LIST]
    assert [s.name for s in tree[1].subcategories] == [
        "Groceries",
        "Restaurants & cafés",
        "Delivery",
    ]


@pytest.mark.db
def test_seeding_twice_adds_nothing(conn, tr_account):
    categories = CategoryService(conn)
    categories.add_starter_list()
    assert categories.add_starter_list() == 0
    assert len(categories.tree()) == len(STARTER_LIST)


@pytest.mark.db
def test_subcategory_is_found_by_name(conn, tr_account):
    categories = CategoryService(conn)
    categories.add_starter_list()
    assert categories.subcategory_id("Groceries") != categories.subcategory_id("Delivery")


@pytest.mark.db
def test_tree_carries_the_ids_the_services_take(conn, tr_account):
    """The Review screen picks from the tree and sends the id back (D-052)."""
    categories = CategoryService(conn)
    categories.add_starter_list()
    [groceries] = [
        s for node in categories.tree() for s in node.subcategories if s.name == "Groceries"
    ]
    assert groceries.subcategory_id == categories.subcategory_id("Groceries")


@pytest.mark.db
def test_unknown_subcategory_is_refused(conn, tr_account):
    categories = CategoryService(conn)
    categories.add_starter_list()
    with pytest.raises(SubcategoryNotFound):
        categories.subcategory_id("Groceriez")


@pytest.mark.db
def test_unknown_household_is_named(conn):
    with pytest.raises(HouseholdNotFound, match="no household named 'nobody'"):
        CategoryService(conn).tree("nobody")
