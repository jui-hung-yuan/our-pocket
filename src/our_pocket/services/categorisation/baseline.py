"""The classical baseline (D-049): a type suggestion, else an accepted rule, else counterparty
memory. The LLM and kNN suggesters will sit beside it, with the same `suggest`."""

from collections.abc import Mapping, Sequence

from our_pocket.services.categorisation.counterparty_memory import CounterpartyMemory
from our_pocket.services.categorisation.entry_words import words
from our_pocket.services.categorisation.models import Entry, Rule, Suggestion

# Entry types whose subcategory needs no learning. Left out of the benchmark (D-050).
TYPE_SUBCATEGORIES: Mapping[str, str] = {
    "space_transfer_in": "Between own accounts / spaces",
    "space_transfer_out": "Between own accounts / spaces",
    "buy": "Buy",
    "sell": "Sell",
    "dividend": "Dividends",
    "interest": "Interest",
}


def suggest(entry: Entry, rules: Sequence[Rule], memory: CounterpartyMemory) -> Suggestion | None:
    """The first source that answers. Rules that disagree give middle, with the rule backed
    by more confirmed entries; low memory counts as no suggestion (D-043)."""
    by_type = TYPE_SUBCATEGORIES.get(entry.entry_type)
    if by_type is not None:
        return Suggestion(by_type, "type", "high", f"type: {entry.entry_type}")
    entry_words = words(entry.counterparty_name, entry.description)
    matching = sorted(
        (rule for rule in rules if rule.word in entry_words),
        key=lambda rule: (-rule.supporting, rule.word),
    )
    if matching:
        best = matching[0]
        agree = all(rule.subcategory == best.subcategory for rule in matching)
        return Suggestion(
            best.subcategory, "rule", "high" if agree else "middle", f"rule: {best.word}"
        )
    remembered = memory.suggest(entry.counterparty_name)
    if remembered is None or remembered.confidence == "low":
        return None
    return remembered
