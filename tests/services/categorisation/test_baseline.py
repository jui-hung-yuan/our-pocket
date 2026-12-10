"""baseline.suggest: the entry type, else an accepted rule, else counterparty memory (D-049),
each rated high, middle or low (D-051)."""

from our_pocket.services.categorisation.baseline import suggest
from our_pocket.services.categorisation.counterparty_memory import CounterpartyMemory
from our_pocket.services.categorisation.models import Rule

NO_MEMORY = CounterpartyMemory.learn([])
FRISCHMARKT_RULE = Rule("frischmarkt", "Groceries", 9)


def test_entry_type_wins_over_everything(entry):
    suggestion = suggest(entry("Frischmarkt", entry_type="buy"), [FRISCHMARKT_RULE], NO_MEMORY)
    assert suggestion.subcategory == "Buy"
    assert (suggestion.source, suggestion.confidence, suggestion.reason) == (
        "type",
        "high",
        "type: buy",
    )


def test_dividends_and_space_transfers_follow_their_type(entry):
    assert suggest(entry(None, entry_type="dividend"), [], NO_MEMORY).subcategory == "Dividends"
    assert (
        suggest(entry("Savings", entry_type="space_transfer_out"), [], NO_MEMORY).subcategory
        == "Between own accounts / spaces"
    )


def test_rule_wins_over_memory(entry, confirmed):
    memory = CounterpartyMemory.learn([confirmed("Frischmarkt", "Delivery")] * 3)
    suggestion = suggest(entry("Frischmarkt"), [FRISCHMARKT_RULE], memory)
    assert suggestion.subcategory == "Groceries"
    assert (suggestion.source, suggestion.confidence, suggestion.reason) == (
        "rule",
        "high",
        "rule: frischmarkt",
    )


def test_disagreeing_rules_give_middle_with_better_backed_rule(entry):
    rules = [Rule("frischmarkt", "Groceries", 30), Rule("lieferung", "Delivery", 6)]
    suggestion = suggest(entry("Frischmarkt", "Lieferung 12"), rules, NO_MEMORY)
    assert (suggestion.subcategory, suggestion.confidence) == ("Groceries", "middle")


def test_agreeing_rules_stay_high(entry):
    rules = [Rule("frischmarkt", "Groceries", 30), Rule("filiale", "Groceries", 6)]
    suggestion = suggest(entry("Frischmarkt Filiale 12"), rules, NO_MEMORY)
    assert (suggestion.confidence, suggestion.reason) == ("high", "rule: frischmarkt")


def test_rule_matches_payment_reference_without_counterparty(entry):
    rules = [Rule("vodafone", "Internet & phone", 5)]
    suggestion = suggest(entry(None, "1043 Vodafone GmbH"), rules, NO_MEMORY)
    assert (suggestion.subcategory, suggestion.source) == ("Internet & phone", "rule")


def test_rule_matches_whole_words_only(entry):
    rules = [Rule("bio", "Groceries", 5)]
    assert suggest(entry("Biomarkt"), rules, NO_MEMORY) is None


def test_memory_answers_when_no_rule_matches(entry, confirmed):
    memory = CounterpartyMemory.learn([confirmed("Stadtwerke Nord", "Rent")])
    suggestion = suggest(entry("Stadtwerke Nord"), [FRISCHMARKT_RULE], memory)
    assert (suggestion.subcategory, suggestion.source, suggestion.confidence) == (
        "Rent",
        "memory",
        "middle",
    )


def test_low_memory_is_no_suggestion(entry, confirmed):
    memory = CounterpartyMemory.learn(
        [confirmed("PayPal Europe", "Groceries"), confirmed("PayPal Europe", "Delivery")]
    )
    assert suggest(entry("PayPal Europe"), [], memory) is None


def test_nothing_known_is_no_suggestion(entry):
    assert suggest(entry("Unbekannt"), [FRISCHMARKT_RULE], NO_MEMORY) is None
