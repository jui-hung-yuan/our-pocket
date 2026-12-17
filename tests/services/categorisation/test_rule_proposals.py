"""propose_rules: words that nearly always mean one subcategory become rule proposals (D-049)."""

from fractions import Fraction

from our_pocket.services.categorisation.models import Rule
from our_pocket.services.categorisation.rule_proposals import RuleProposal, propose_rules

# Subcategory ids: the suggesters only compare them.
GROCERIES = 1
DELIVERY = 2
INTERNET = 4
RENT = 5


def test_word_in_five_entries_of_one_subcategory_is_proposed(confirmed):
    entries = [confirmed(f"Frischmarkt Filiale {n}", GROCERIES) for n in range(5)]
    assert RuleProposal("frischmarkt", GROCERIES, 5, 5) in propose_rules(entries)


def test_four_entries_are_not_enough(confirmed):
    entries = [confirmed("Frischmarkt", GROCERIES)] * 4
    assert propose_rules(entries) == []


def test_word_under_ninety_percent_is_not_proposed(confirmed):
    entries = [confirmed("Frischmarkt", GROCERIES)] * 8 + [confirmed("Frischmarkt", DELIVERY)]
    assert propose_rules(entries) == []  # 8 of 9 is 88.9%


def test_nine_of_ten_is_proposed_with_both_counts(confirmed):
    entries = [confirmed("Frischmarkt", GROCERIES)] * 9 + [confirmed("Frischmarkt", DELIVERY)]
    assert propose_rules(entries) == [RuleProposal("frischmarkt", GROCERIES, 9, 10)]


def test_mixed_counterparty_word_never_proposed_but_reference_word_is(confirmed):
    entries = [
        confirmed("PayPal Europe", subcategory, description=f"{merchant} purchase")
        for subcategory, merchant in [(INTERNET, "vodafone")] * 5 + [(DELIVERY, "lieferdienst")] * 5
    ]
    proposed = {proposal.word for proposal in propose_rules(entries)}
    assert "paypal" not in proposed
    assert {"vodafone", "lieferdienst"} <= proposed


def test_decided_words_are_not_proposed_again(confirmed):
    entries = [confirmed("Frischmarkt", GROCERIES)] * 5
    assert propose_rules(entries, decided_words={"frischmarkt"}) == []


def test_a_word_counts_once_per_entry(confirmed):
    """'Frischmarkt' in both name and reference is still one entry with the word."""
    entries = [confirmed("Frischmarkt", GROCERIES, description="Frischmarkt sagt danke")] * 4
    assert propose_rules(entries) == []


def test_proposals_sorted_by_supporting_entries(confirmed):
    entries = [confirmed("Frischmarkt", GROCERIES)] * 6 + [confirmed("Stadtwerke", RENT)] * 8
    assert [p.word for p in propose_rules(entries)] == ["stadtwerke", "frischmarkt"]


def test_thresholds_can_be_swept(confirmed):
    entries = [confirmed("Frischmarkt", GROCERIES)] * 3
    assert propose_rules(entries, min_entries=3, min_share=Fraction(1)) == [
        RuleProposal("frischmarkt", GROCERIES, 3, 3)
    ]


def test_proposal_becomes_a_rule():
    assert RuleProposal("frischmarkt", GROCERIES, 9, 10).as_rule() == Rule(
        "frischmarkt", GROCERIES, 9
    )
