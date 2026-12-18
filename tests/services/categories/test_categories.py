"""CategoryService: the starter list (D-041), finding a subcategory by name, and the edits
members make, which must never lose an entry's subcategory or a type suggestion (D-058)."""

import pytest
from sqlalchemy import select

from our_pocket.db.schema import ledger_entry
from our_pocket.services.categories import (
    STARTER_LIST,
    CategoryNotFound,
    CategoryService,
    EditRefused,
    HouseholdNotFound,
    NameTaken,
    SubcategoryNode,
    SubcategoryNotFound,
)
from our_pocket.services.categorisation import ConfirmationService, RuleService, SuggestionService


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


# ---------------------------------------------------------------- edits (U15, U17, D-058)

GROCER = "Example Market"


def _where(categories: CategoryService, subcategory_name: str) -> tuple[str, SubcategoryNode]:
    """The category a subcategory sits in, and its node."""
    [found] = [
        (node.name, sub)
        for node in categories.tree()
        for sub in node.subcategories
        if sub.name == subcategory_name
    ]
    return found


def _confirmed(ledger) -> dict[int, tuple[int, bool]]:
    """Confirmed entries: subcategory id and blind flag, by entry id."""
    return {
        c.entry_id: (c.subcategory_id, c.blind) for c in ConfirmationService(ledger).confirmed()
    }


def _accept_market_rule(ledger, entry_ids, subcategory) -> list[int]:
    """Five Example Market entries confirmed blind as Groceries, the proposed rule accepted;
    returns the confirmed ids."""
    ids = entry_ids(GROCER)[:5]
    for entry_id in ids:
        ConfirmationService(ledger).confirm(entry_id, subcategory("Groceries"), blind=True)
    RuleService(ledger).accept("market", subcategory("Groceries"))
    return ids


def _type_suggestion(ledger, entry_type: str) -> int | None:
    entry_id = ledger.execute(
        select(ledger_entry.c.id).where(ledger_entry.c.entry_type == entry_type).limit(1)
    ).scalar_one()
    suggestion = SuggestionService(ledger).suggestions([entry_id])[entry_id]
    return None if suggestion is None else suggestion.subcategory_id


@pytest.mark.db
def test_a_renamed_subcategory_keeps_its_entries_rules_and_entry_types(
    ledger, entry_ids, subcategory
):
    """Type suggestions used to be found by starter name: renaming Taxes silently left every
    tax line without one, and out of the backlog too."""
    confirmed = _accept_market_rule(ledger, entry_ids, subcategory)
    categories = CategoryService(ledger)
    groceries, taxes = subcategory("Groceries"), subcategory("Taxes")
    categories.rename_subcategory(groceries, "Supermarket")
    categories.rename_subcategory(taxes, "Tax")
    assert {_confirmed(ledger)[i][0] for i in confirmed} == {groceries}
    assert _where(categories, "Supermarket")[1].rules == 1
    assert _type_suggestion(ledger, "tax") == taxes


@pytest.mark.db
def test_merging_moves_confirmations_with_their_blind_flag_rules_and_entry_types(
    ledger, entry_ids, subcategory
):
    """No entry may silently lose its subcategory (U17), and a blind pick stays in the gold
    set (D-050)."""
    confirmed = _accept_market_rule(ledger, entry_ids, subcategory)
    categories = CategoryService(ledger)
    groceries, food_supplies = subcategory("Groceries"), subcategory("Food & supplies")
    bank_fees, taxes = subcategory("Bank fees"), subcategory("Taxes")
    categories.remove_subcategory(groceries, move_to=food_supplies)
    categories.remove_subcategory(bank_fees, move_to=taxes)
    assert {_confirmed(ledger)[i] for i in confirmed} == {(food_supplies, True)}
    assert _where(categories, "Food & supplies")[1].rules == 1
    assert _type_suggestion(ledger, "fee") == taxes
    assert "Groceries" not in categories.subcategory_names().values()


@pytest.mark.db
def test_removing_to_uncategorised_deletes_its_confirmations_and_rules(
    ledger, entry_ids, subcategory
):
    """Its entries go back to the backlog; a rule left pointing at nothing would break
    suggestions."""
    confirmed = _accept_market_rule(ledger, entry_ids, subcategory)
    CategoryService(ledger).remove_subcategory(subcategory("Groceries"))
    assert not set(confirmed) & set(_confirmed(ledger))
    assert RuleService(ledger).accepted() == []


@pytest.mark.db
def test_a_subcategory_an_entry_type_is_set_to_needs_somewhere_to_go(ledger, subcategory):
    """Else buys would have no subcategory, and they never reach the backlog to get one."""
    categories = CategoryService(ledger)
    with pytest.raises(EditRefused, match="entry types"):
        categories.remove_subcategory(subcategory("Buy"))
    assert _where(categories, "Buy")[1].entry_types == ("buy",)


@pytest.mark.db
def test_a_subcategory_name_is_taken_in_every_category(ledger, subcategory):
    """A typed name becomes its id (D-052), so two subcategories may not share one."""
    categories = CategoryService(ledger)
    pets = _category_id(categories, "Pets")
    with pytest.raises(NameTaken, match="'Groceries' is already a subcategory, in Food"):
        categories.add_subcategory(pets, "  Groceries ")
    with pytest.raises(NameTaken):
        categories.rename_subcategory(subcategory("Delivery"), "Groceries")
    for blank in ("   ", "\x1c"):
        with pytest.raises(EditRefused, match="empty"):
            categories.add_subcategory(pets, blank)
    categories.rename_subcategory(subcategory("Delivery"), "Delivery")


@pytest.mark.db
def test_moving_a_subcategory_places_it_and_its_entries_follow(ledger, entry_ids, subcategory):
    """An entry's category follows its subcategory (D-041); a drop lands where it was
    dropped, and the category left behind closes the gap."""
    _accept_market_rule(ledger, entry_ids, subcategory)
    categories = CategoryService(ledger)
    shopping = _category_id(categories, "Shopping")
    categories.move_subcategory(
        subcategory("Groceries"), shopping, before=subcategory("Electronics")
    )
    assert _names(categories, "Shopping") == [
        "Clothing",
        "Groceries",
        "Electronics",
        "General / online retail",
    ]
    assert _names(categories, "Food") == ["Restaurants & cafés", "Delivery"]
    assert _where(categories, "Groceries")[1].entries == 5
    categories.move_subcategory(subcategory("Clothing"), shopping)
    assert _names(categories, "Shopping")[-1] == "Clothing"


@pytest.mark.db
def test_a_category_with_subcategories_is_removed_only_into_another(ledger, subcategory):
    categories = CategoryService(ledger)
    pets, food = _category_id(categories, "Pets"), _category_id(categories, "Food")
    with pytest.raises(EditRefused):
        categories.remove_category(pets)
    with pytest.raises(EditRefused):
        categories.remove_category(pets, move_to=pets)
    categories.remove_category(pets, move_to=food)
    assert "Pets" not in [node.name for node in categories.tree()]
    assert _names(categories, "Food")[-2:] == ["Food & supplies", "Vet"]


@pytest.mark.db
def test_a_new_category_goes_last_and_says_whether_it_is_spending(ledger):
    """Spending leaves out Income, Transfers and Investments (D-041); renaming one must not
    put it back in."""
    categories = CategoryService(ledger)
    income = _category_id(categories, "Income")
    categories.rename_category(income, "Earnings")
    categories.add_category("Side business", in_spending=False)
    with pytest.raises(NameTaken):
        categories.add_category("Food")
    spending = {node.name: node.in_spending for node in categories.tree()}
    assert spending["Earnings"] is False
    assert spending["Food"] is True
    assert list(spending)[-1] == "Side business"
    assert spending["Side business"] is False


def _category_id(categories: CategoryService, name: str) -> int:
    [found] = [node.category_id for node in categories.tree() if node.name == name]
    return found


def _names(categories: CategoryService, category_name: str) -> list[str]:
    [node] = [node for node in categories.tree() if node.name == category_name]
    return [sub.name for sub in node.subcategories]


@pytest.mark.db
def test_another_households_list_is_out_of_reach(ledger, subcategory):
    """Ids are only numbers: one typed by hand, or sent by a bug, must not change another
    household's list or pull its entries into ours."""
    categories = CategoryService(ledger)
    categories.add_starter_list("Neighbours")
    theirs = categories.tree("Neighbours")
    their_food = next(node for node in theirs if node.name == "Food")
    their_groceries = their_food.subcategories[0].subcategory_id
    with pytest.raises(CategoryNotFound):
        categories.rename_category(their_food.category_id, "Eating")
    with pytest.raises(CategoryNotFound):
        categories.add_subcategory(their_food.category_id, "Snacks")
    with pytest.raises(CategoryNotFound):
        categories.remove_category(_category_id(categories, "Pets"), move_to=their_food.category_id)
    with pytest.raises(SubcategoryNotFound):
        categories.rename_subcategory(their_groceries, "Market")
    with pytest.raises(SubcategoryNotFound):
        categories.remove_subcategory(their_groceries)
    with pytest.raises(SubcategoryNotFound):
        categories.remove_subcategory(subcategory("Delivery"), move_to=their_groceries)
    with pytest.raises(CategoryNotFound):
        categories.move_subcategory(subcategory("Delivery"), their_food.category_id)
    assert categories.tree("Neighbours") == theirs
