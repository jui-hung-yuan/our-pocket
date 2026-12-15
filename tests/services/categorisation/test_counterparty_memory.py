"""CounterpartyMemory: the subcategory most often confirmed for a counterparty name, and
how sure that is (D-051)."""

from datetime import date

from our_pocket.services.categorisation.counterparty_memory import CounterpartyMemory

# Subcategory ids: the suggesters only compare them.
GROCERIES = 1
DELIVERY = 2
UTILITIES = 3
INTERNET = 4
BANK_FEES = 6


def test_two_consistent_confirmations_are_high(confirmed):
    memory = CounterpartyMemory.learn([confirmed("Stadtwerke Nord", UTILITIES)] * 2)
    suggestion = memory.suggest("Stadtwerke Nord")
    assert (suggestion.subcategory_id, suggestion.source, suggestion.confidence) == (
        UTILITIES,
        "memory",
        "high",
    )
    assert suggestion.reason == "memory: 2 of 2"


def test_one_confirmation_is_middle(confirmed):
    memory = CounterpartyMemory.learn([confirmed("Stadtwerke Nord", UTILITIES)])
    suggestion = memory.suggest("Stadtwerke Nord")
    assert suggestion.confidence == "middle"
    assert suggestion.reason == "memory: confirmed once"


def test_mixed_counterparty_is_low_and_an_intermediary(confirmed):
    memory = CounterpartyMemory.learn(
        [
            confirmed("PayPal Europe", GROCERIES),
            confirmed("PayPal Europe", INTERNET),
            confirmed("PayPal Europe", GROCERIES),
        ]
    )
    assert memory.suggest("PayPal Europe").confidence == "low"
    assert memory.is_intermediary("PayPal Europe")


def test_nine_of_ten_is_high_eight_of_ten_is_low(confirmed):
    nine = [confirmed("Frischmarkt", GROCERIES)] * 9 + [confirmed("Frischmarkt", DELIVERY)]
    eight = [confirmed("Frischmarkt", GROCERIES)] * 8 + [confirmed("Frischmarkt", DELIVERY)] * 2
    assert CounterpartyMemory.learn(nine).suggest("Frischmarkt").confidence == "high"
    assert CounterpartyMemory.learn(eight).suggest("Frischmarkt").confidence == "low"


def test_consistent_counterparty_is_not_an_intermediary(confirmed):
    memory = CounterpartyMemory.learn([confirmed("Frischmarkt", GROCERIES)] * 3)
    assert not memory.is_intermediary("Frischmarkt")
    assert not memory.is_intermediary("never seen")


def test_other_spelling_is_another_counterparty(confirmed):
    memory = CounterpartyMemory.learn([confirmed("Frischmarkt GmbH-Zw", GROCERIES)] * 2)
    assert memory.suggest("Frischmarkt GmbH Filiale 12") is None


def test_case_and_extra_spaces_are_the_same_counterparty(confirmed):
    memory = CounterpartyMemory.learn([confirmed("Stadtwerke Nord", UTILITIES)] * 2)
    assert memory.suggest("  STADTWERKE   NORD ").confidence == "high"


def test_entry_without_counterparty_is_not_learned(confirmed):
    memory = CounterpartyMemory.learn([confirmed(None, BANK_FEES), confirmed("", BANK_FEES)])
    assert memory.suggest(None) is None
    assert memory.suggest("") is None


def test_a_tie_goes_to_the_most_recently_booked(confirmed):
    memory = CounterpartyMemory.learn(
        [
            confirmed("Frischmarkt", DELIVERY, booked=date(2026, 3, 1)),
            confirmed("Frischmarkt", GROCERIES, booked=date(2026, 1, 1)),
        ]
    )
    assert memory.suggest("Frischmarkt").subcategory_id == DELIVERY
