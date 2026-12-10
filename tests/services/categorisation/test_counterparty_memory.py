"""CounterpartyMemory: the subcategory most often confirmed for a counterparty name, and
how sure that is (D-051)."""

from datetime import date

from our_pocket.services.categorisation.counterparty_memory import CounterpartyMemory


def test_two_consistent_confirmations_are_high(confirmed):
    memory = CounterpartyMemory.learn(
        [confirmed("Stadtwerke Nord", "Utilities (power/gas/water)")] * 2
    )
    suggestion = memory.suggest("Stadtwerke Nord")
    assert (suggestion.subcategory, suggestion.source, suggestion.confidence) == (
        "Utilities (power/gas/water)",
        "memory",
        "high",
    )
    assert suggestion.reason == "memory: 2 of 2"


def test_one_confirmation_is_middle(confirmed):
    memory = CounterpartyMemory.learn([confirmed("Stadtwerke Nord", "Utilities (power/gas/water)")])
    suggestion = memory.suggest("Stadtwerke Nord")
    assert suggestion.confidence == "middle"
    assert suggestion.reason == "memory: confirmed once"


def test_mixed_counterparty_is_low_and_an_intermediary(confirmed):
    memory = CounterpartyMemory.learn(
        [
            confirmed("PayPal Europe", "Groceries"),
            confirmed("PayPal Europe", "Internet & phone"),
            confirmed("PayPal Europe", "Groceries"),
        ]
    )
    assert memory.suggest("PayPal Europe").confidence == "low"
    assert memory.is_intermediary("PayPal Europe")


def test_nine_of_ten_is_high_eight_of_ten_is_low(confirmed):
    nine = [confirmed("Frischmarkt", "Groceries")] * 9 + [confirmed("Frischmarkt", "Delivery")]
    eight = [confirmed("Frischmarkt", "Groceries")] * 8 + [confirmed("Frischmarkt", "Delivery")] * 2
    assert CounterpartyMemory.learn(nine).suggest("Frischmarkt").confidence == "high"
    assert CounterpartyMemory.learn(eight).suggest("Frischmarkt").confidence == "low"


def test_consistent_counterparty_is_not_an_intermediary(confirmed):
    memory = CounterpartyMemory.learn([confirmed("Frischmarkt", "Groceries")] * 3)
    assert not memory.is_intermediary("Frischmarkt")
    assert not memory.is_intermediary("never seen")


def test_other_spelling_is_another_counterparty(confirmed):
    memory = CounterpartyMemory.learn([confirmed("Frischmarkt GmbH-Zw", "Groceries")] * 2)
    assert memory.suggest("Frischmarkt GmbH Filiale 12") is None


def test_case_and_extra_spaces_are_the_same_counterparty(confirmed):
    memory = CounterpartyMemory.learn(
        [confirmed("Stadtwerke Nord", "Utilities (power/gas/water)")] * 2
    )
    assert memory.suggest("  STADTWERKE   NORD ").confidence == "high"


def test_entry_without_counterparty_is_not_learned(confirmed):
    memory = CounterpartyMemory.learn([confirmed(None, "Bank fees"), confirmed("", "Bank fees")])
    assert memory.suggest(None) is None
    assert memory.suggest("") is None


def test_a_tie_goes_to_the_most_recently_booked(confirmed):
    memory = CounterpartyMemory.learn(
        [
            confirmed("Frischmarkt", "Delivery", booked=date(2026, 3, 1)),
            confirmed("Frischmarkt", "Groceries", booked=date(2026, 1, 1)),
        ]
    )
    assert memory.suggest("Frischmarkt").subcategory == "Delivery"
