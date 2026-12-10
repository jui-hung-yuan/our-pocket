"""RuleService and SuggestionService: accepted rules turn matching unconfirmed entries green,
and never touch a confirmation (D-051)."""

import pytest

from our_pocket.services.categorisation import (
    ConfirmationService,
    RuleNotProposed,
    RuleService,
    SubcategoryNotFound,
    SuggestionService,
)

pytestmark = pytest.mark.db

GROCER = "Example Market"


def _confirm_five_groceries(ledger, entry_ids) -> list[int]:
    ids = entry_ids(GROCER)
    for entry_id in ids[:5]:
        ConfirmationService(ledger).confirm(entry_id, "Groceries", blind=True)
    return ids[5:]


def test_accepting_a_rule_suggests_for_matching_unconfirmed_entries(ledger, entry_ids):
    rest = _confirm_five_groceries(ledger, entry_ids)
    assert rest
    assert RuleService(ledger).accept("market", "Groceries") == len(rest)
    suggestions = SuggestionService(ledger).suggestions(rest)
    assert {(s.subcategory, s.source, s.confidence) for s in suggestions.values()} == {
        ("Groceries", "rule", "high")
    }


def test_accepting_a_rule_never_changes_a_confirmed_entry(ledger, entry_ids):
    *groceries, delivery = entry_ids(GROCER)
    assert len(groceries) >= 9  # 9 of 10 still proposes the rule
    for entry_id in groceries:
        ConfirmationService(ledger).confirm(entry_id, "Groceries", blind=True)
    ConfirmationService(ledger).confirm(delivery, "Delivery", blind=False)
    RuleService(ledger).accept("market", "Groceries")
    [kept] = [c for c in ConfirmationService(ledger).confirmed() if c.entry_id == delivery]
    assert kept.subcategory == "Delivery"
    assert SuggestionService(ledger).suggestions([delivery]) == {delivery: None}


def test_rule_results_never_become_confirmations(ledger, entry_ids):
    _confirm_five_groceries(ledger, entry_ids)
    before = ConfirmationService(ledger).confirmed()
    RuleService(ledger).accept("market", "Groceries")
    assert ConfirmationService(ledger).confirmed() == before


def test_rejected_word_is_not_proposed_again(ledger, entry_ids):
    _confirm_five_groceries(ledger, entry_ids)
    rules = RuleService(ledger)
    assert "market" in {p.word for p in rules.proposals()}
    rules.reject("market")
    assert "market" not in {p.word for p in rules.proposals()}
    assert rules.accepted() == []


def test_accepted_word_is_not_proposed_again(ledger, entry_ids):
    _confirm_five_groceries(ledger, entry_ids)
    rules = RuleService(ledger)
    rules.accept("market", "Groceries")
    assert "market" not in {p.word for p in rules.proposals()}


def test_removed_rule_can_be_proposed_again(ledger, entry_ids):
    _confirm_five_groceries(ledger, entry_ids)
    rules = RuleService(ledger)
    rules.accept("market", "Groceries")
    rules.remove("market")
    assert rules.accepted() == []
    assert "market" in {p.word for p in rules.proposals()}


def test_accepted_rules_count_their_supporting_entries(ledger, entry_ids):
    _confirm_five_groceries(ledger, entry_ids)
    rules = RuleService(ledger)
    rules.accept("market", "Groceries")
    [rule] = rules.accepted()
    assert (rule.word, rule.subcategory, rule.supporting) == ("market", "Groceries", 5)


def test_accepting_with_an_unknown_subcategory_is_refused(ledger, entry_ids):
    _confirm_five_groceries(ledger, entry_ids)
    with pytest.raises(SubcategoryNotFound):
        RuleService(ledger).accept("market", "Groceriez")


def test_memory_suggests_once_a_counterparty_is_confirmed(ledger, entry_ids):
    first, second, *_ = entry_ids("Example Bakery")
    ConfirmationService(ledger).confirm(first, "Restaurants & cafés", blind=True)
    suggestion = SuggestionService(ledger).suggestions([second])[second]
    assert (suggestion.subcategory, suggestion.source, suggestion.confidence) == (
        "Restaurants & cafés",
        "memory",
        "middle",
    )


def test_accepting_a_word_that_is_not_proposed_is_refused(ledger, entry_ids):
    """No rule is written by hand (D-049): only a current proposal can be accepted."""
    _confirm_five_groceries(ledger, entry_ids)
    with pytest.raises(RuleNotProposed):
        RuleService(ledger).accept("frisch markt", "Groceries")
    assert RuleService(ledger).accepted() == []


def test_accepting_a_proposal_for_another_subcategory_is_refused(ledger, entry_ids):
    _confirm_five_groceries(ledger, entry_ids)
    with pytest.raises(RuleNotProposed):
        RuleService(ledger).accept("market", "Delivery")
