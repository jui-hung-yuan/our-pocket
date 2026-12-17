"""RuleService and SuggestionService: accepted rules turn matching unconfirmed entries green,
and never touch a confirmation (D-051)."""

import pytest
from sqlalchemy import select

from our_pocket.db.schema import ledger_entry
from our_pocket.services.categorisation import (
    ConfirmationService,
    RuleNotProposed,
    RuleService,
    SuggestionService,
)

pytestmark = pytest.mark.db

GROCER = "Example Market"


def _confirm_five_groceries(ledger, entry_ids, subcategory) -> list[int]:
    ids = entry_ids(GROCER)
    for entry_id in ids[:5]:
        ConfirmationService(ledger).confirm(entry_id, subcategory("Groceries"), blind=True)
    return ids[5:]


def test_accepting_a_rule_suggests_for_matching_unconfirmed_entries(ledger, entry_ids, subcategory):
    rest = _confirm_five_groceries(ledger, entry_ids, subcategory)
    assert rest
    assert RuleService(ledger).accept("market", subcategory("Groceries")) == len(rest)
    suggestions = SuggestionService(ledger).suggestions(rest)
    assert {(s.subcategory_id, s.source, s.confidence) for s in suggestions.values()} == {
        (subcategory("Groceries"), "rule", "high")
    }


def test_accepting_a_rule_never_changes_a_confirmed_entry(ledger, entry_ids, subcategory):
    *groceries, delivery = entry_ids(GROCER)
    assert len(groceries) >= 9  # 9 of 10 still proposes the rule
    for entry_id in groceries:
        ConfirmationService(ledger).confirm(entry_id, subcategory("Groceries"), blind=True)
    ConfirmationService(ledger).confirm(delivery, subcategory("Delivery"), blind=False)
    RuleService(ledger).accept("market", subcategory("Groceries"))
    [kept] = [c for c in ConfirmationService(ledger).confirmed() if c.entry_id == delivery]
    assert kept.subcategory_id == subcategory("Delivery")
    assert SuggestionService(ledger).suggestions([delivery]) == {delivery: None}


def test_rule_results_never_become_confirmations(ledger, entry_ids, subcategory):
    _confirm_five_groceries(ledger, entry_ids, subcategory)
    before = ConfirmationService(ledger).confirmed()
    RuleService(ledger).accept("market", subcategory("Groceries"))
    assert ConfirmationService(ledger).confirmed() == before


def test_rejected_word_is_not_proposed_again(ledger, entry_ids, subcategory):
    _confirm_five_groceries(ledger, entry_ids, subcategory)
    rules = RuleService(ledger)
    assert "market" in {p.word for p in rules.proposals()}
    rules.reject("market")
    assert "market" not in {p.word for p in rules.proposals()}
    assert rules.accepted() == []


def test_accepted_word_is_not_proposed_again(ledger, entry_ids, subcategory):
    _confirm_five_groceries(ledger, entry_ids, subcategory)
    rules = RuleService(ledger)
    rules.accept("market", subcategory("Groceries"))
    assert "market" not in {p.word for p in rules.proposals()}


def test_removed_rule_can_be_proposed_again(ledger, entry_ids, subcategory):
    _confirm_five_groceries(ledger, entry_ids, subcategory)
    rules = RuleService(ledger)
    rules.accept("market", subcategory("Groceries"))
    rules.remove("market")
    assert rules.accepted() == []
    assert "market" in {p.word for p in rules.proposals()}


def test_accepted_rules_count_their_supporting_entries(ledger, entry_ids, subcategory):
    _confirm_five_groceries(ledger, entry_ids, subcategory)
    rules = RuleService(ledger)
    rules.accept("market", subcategory("Groceries"))
    [rule] = rules.accepted()
    assert (rule.word, rule.subcategory_id, rule.supporting) == (
        "market",
        subcategory("Groceries"),
        5,
    )


def test_accepting_with_an_unknown_subcategory_is_refused(ledger, entry_ids, subcategory):
    _confirm_five_groceries(ledger, entry_ids, subcategory)
    with pytest.raises(RuleNotProposed):
        RuleService(ledger).accept("market", 999_999)


def test_memory_suggests_once_a_counterparty_is_confirmed(ledger, entry_ids, subcategory):
    first, second, *_ = entry_ids("Example Bakery")
    ConfirmationService(ledger).confirm(first, subcategory("Restaurants & cafés"), blind=True)
    suggestion = SuggestionService(ledger).suggestions([second])[second]
    assert (suggestion.subcategory_id, suggestion.source, suggestion.confidence) == (
        subcategory("Restaurants & cafés"),
        "memory",
        "middle",
    )


def test_accepting_a_word_that_is_not_proposed_is_refused(ledger, entry_ids, subcategory):
    """No rule is written by hand (D-049): only a current proposal can be accepted."""
    _confirm_five_groceries(ledger, entry_ids, subcategory)
    with pytest.raises(RuleNotProposed):
        RuleService(ledger).accept("frisch markt", subcategory("Groceries"))
    assert RuleService(ledger).accepted() == []


def test_accepting_a_proposal_for_another_subcategory_is_refused(ledger, entry_ids, subcategory):
    _confirm_five_groceries(ledger, entry_ids, subcategory)
    with pytest.raises(RuleNotProposed):
        RuleService(ledger).accept("market", subcategory("Delivery"))


def test_entry_type_is_suggested_as_its_starter_list_subcategory(ledger, subcategory):
    """TYPE_SUBCATEGORIES holds names; the service turns them into this household's ids."""
    transfer = ledger.execute(
        select(ledger_entry.c.id).where(ledger_entry.c.entry_type == "space_transfer_out").limit(1)
    ).scalar_one()
    suggestion = SuggestionService(ledger).suggestions([transfer])[transfer]
    assert (suggestion.subcategory_id, suggestion.source) == (
        subcategory("Between own accounts / spaces"),
        "type",
    )


@pytest.mark.parametrize(("entry_type", "expected"), [("tax", "Taxes"), ("fee", "Bank fees")])
def test_tax_and_fee_lines_are_set_by_type_never_picked(ledger, subcategory, entry_type, expected):
    """Tax on interest and bank fees have no name to learn from: picked by hand, every month."""
    line = ledger.execute(
        select(ledger_entry.c.id).where(ledger_entry.c.entry_type == entry_type).limit(1)
    ).scalar_one()
    suggestion = SuggestionService(ledger).suggestions([line])[line]
    assert (suggestion.subcategory_id, suggestion.source) == (subcategory(expected), "type")
    assert line not in {entry.entry_id for entry in ConfirmationService(ledger).unconfirmed()}
