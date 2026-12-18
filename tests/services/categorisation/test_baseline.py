"""baseline.suggest: the entry type, else an accepted rule, else counterparty memory (D-049),
each rated high, middle or low (D-051)."""

from our_pocket.services.categorisation.baseline import suggest
from our_pocket.services.categorisation.counterparty_memory import CounterpartyMemory
from our_pocket.services.categorisation.models import Rule

# Subcategory ids: the suggesters only compare them.
GROCERIES = 1
DELIVERY = 2
INTERNET = 4
RENT = 5
BUY = 7
DIVIDENDS = 8
OWN_ACCOUNTS = 9

BY_TYPE = {"buy": BUY, "dividend": DIVIDENDS, "space_transfer_out": OWN_ACCOUNTS}

NO_MEMORY = CounterpartyMemory.learn([])
FRISCHMARKT_RULE = Rule("frischmarkt", GROCERIES, 9)


def test_entry_type_wins_over_everything(entry):
    suggestion = suggest(
        entry("Frischmarkt", entry_type="buy"),
        [FRISCHMARKT_RULE],
        NO_MEMORY,
        type_subcategories=BY_TYPE,
    )
    assert suggestion.subcategory_id == BUY
    assert (suggestion.source, suggestion.confidence, suggestion.reason) == (
        "type",
        "high",
        "type: buy",
    )


def test_dividends_and_space_transfers_follow_their_type(entry):
    def by_type(entry_type: str) -> int:
        return suggest(
            entry(None, entry_type=entry_type), [], NO_MEMORY, type_subcategories=BY_TYPE
        ).subcategory_id

    assert by_type("dividend") == DIVIDENDS
    assert by_type("space_transfer_out") == OWN_ACCOUNTS


def test_type_without_a_subcategory_falls_through_to_rules(entry):
    """A starter-list subcategory renamed or not seeded: the type no longer answers."""
    suggestion = suggest(entry("Frischmarkt", entry_type="buy"), [FRISCHMARKT_RULE], NO_MEMORY)
    assert suggestion.source == "rule"


def test_rule_wins_over_memory(entry, confirmed):
    memory = CounterpartyMemory.learn([confirmed("Frischmarkt", DELIVERY)] * 3)
    suggestion = suggest(entry("Frischmarkt"), [FRISCHMARKT_RULE], memory)
    assert suggestion.subcategory_id == GROCERIES
    assert (suggestion.source, suggestion.confidence, suggestion.reason) == (
        "rule",
        "high",
        "rule: frischmarkt",
    )


def test_disagreeing_rules_give_middle_with_better_backed_rule(entry):
    rules = [Rule("frischmarkt", GROCERIES, 30), Rule("lieferung", DELIVERY, 6)]
    suggestion = suggest(entry("Frischmarkt", "Lieferung 12"), rules, NO_MEMORY)
    assert (suggestion.subcategory_id, suggestion.confidence) == (GROCERIES, "middle")


def test_agreeing_rules_stay_high(entry):
    rules = [Rule("frischmarkt", GROCERIES, 30), Rule("filiale", GROCERIES, 6)]
    suggestion = suggest(entry("Frischmarkt Filiale 12"), rules, NO_MEMORY)
    assert (suggestion.confidence, suggestion.reason) == ("high", "rule: frischmarkt")


def test_rule_matches_payment_reference_without_counterparty(entry):
    rules = [Rule("vodafone", INTERNET, 5)]
    suggestion = suggest(entry(None, "1043 Vodafone GmbH"), rules, NO_MEMORY)
    assert (suggestion.subcategory_id, suggestion.source) == (INTERNET, "rule")


def test_rule_matches_whole_words_only(entry):
    rules = [Rule("bio", GROCERIES, 5)]
    assert suggest(entry("Biomarkt"), rules, NO_MEMORY) is None


def test_memory_answers_when_no_rule_matches(entry, confirmed):
    memory = CounterpartyMemory.learn([confirmed("Stadtwerke Nord", RENT)])
    suggestion = suggest(entry("Stadtwerke Nord"), [FRISCHMARKT_RULE], memory)
    assert (suggestion.subcategory_id, suggestion.source, suggestion.confidence) == (
        RENT,
        "memory",
        "middle",
    )


def test_low_memory_is_no_suggestion(entry, confirmed):
    memory = CounterpartyMemory.learn(
        [confirmed("PayPal Europe", GROCERIES), confirmed("PayPal Europe", DELIVERY)]
    )
    assert suggest(entry("PayPal Europe"), [], memory) is None


def test_nothing_known_is_no_suggestion(entry):
    assert suggest(entry("Unbekannt"), [FRISCHMARKT_RULE], NO_MEMORY) is None


def test_a_mixed_counterparty_gets_nothing_from_memory(entry, confirmed):
    """Two PayPal picks the same way would otherwise turn every PayPal entry green (D-056)."""
    memory = CounterpartyMemory.learn([confirmed("PayPal Europe", DELIVERY)] * 2)
    assert suggest(entry("PayPal Europe"), [], memory).confidence == "high"
    assert suggest(entry("PayPal Europe"), [], memory, mixed={"paypal europe"}) is None


def test_a_rule_on_a_mixed_counterparty_never_looks_right(entry):
    vodafone = Rule("vodafone", INTERNET, 5)
    paypal = entry("PayPal Europe", "1043 Vodafone GmbH")
    suggestion = suggest(paypal, [vodafone], NO_MEMORY, mixed={"paypal europe"})
    assert (suggestion.subcategory_id, suggestion.confidence) == (INTERNET, "middle")
    assert suggest(paypal, [vodafone], NO_MEMORY).confidence == "high"
