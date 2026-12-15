"""Rule proposals (D-049): a word that nearly always means one subcategory in confirmed
entries is offered as a rule. A word shared by many merchants (gmbh, paypal) fails the share,
so it is never offered."""

from collections import Counter, defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from fractions import Fraction

from our_pocket.services.categorisation.entry_words import words
from our_pocket.services.categorisation.models import ConfirmedEntry, Rule

MIN_ENTRIES = 5
MIN_SHARE = Fraction(9, 10)


@dataclass(frozen=True)
class RuleProposal:
    """`supporting` of the `containing` confirmed entries with the word are in the
    subcategory."""

    word: str
    subcategory_id: int
    supporting: int
    containing: int

    def as_rule(self) -> Rule:
        return Rule(self.word, self.subcategory_id, self.supporting)


def propose_rules(
    confirmed: Iterable[ConfirmedEntry],
    decided_words: Collection[str] = (),
    *,
    min_entries: int = MIN_ENTRIES,
    min_share: Fraction = MIN_SHARE,
) -> list[RuleProposal]:
    """Words in `min_entries`+ confirmed entries, `min_share`+ of them in one subcategory,
    not already accepted or rejected. Most supporting entries first."""
    by_word: defaultdict[str, Counter[int]] = defaultdict(Counter)
    for entry in confirmed:
        for word in words(entry.counterparty_name, entry.description):
            by_word[word][entry.subcategory_id] += 1
    proposals = []
    for word, subcategories in by_word.items():
        if word in decided_words:
            continue
        containing = subcategories.total()
        subcategory_id, supporting = subcategories.most_common(1)[0]
        if containing >= min_entries and Fraction(supporting, containing) >= min_share:
            proposals.append(RuleProposal(word, subcategory_id, supporting, containing))
    return sorted(proposals, key=lambda proposal: (-proposal.supporting, proposal.word))
