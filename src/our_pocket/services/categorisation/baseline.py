"""The classical baseline (D-049): a type suggestion, else an accepted rule, else counterparty
memory. The LLM and kNN suggesters will sit beside it, with the same `suggest`."""

from collections.abc import Collection, Mapping, Sequence
from types import MappingProxyType

from our_pocket.services.categorisation.counterparty_memory import (
    CounterpartyMemory,
    counterparty_key,
)
from our_pocket.services.categorisation.entry_words import words
from our_pocket.services.categorisation.models import Confidence, Entry, Rule, Suggestion

# Entry types whose subcategory needs no learning, by starter-list name; the service turns
# the names into ids. Left out of the benchmark (D-050).
TYPE_SUBCATEGORIES: Mapping[str, str] = {
    "space_transfer_in": "Between own accounts / spaces",
    "space_transfer_out": "Between own accounts / spaces",
    "buy": "Buy",
    "sell": "Sell",
    "dividend": "Dividends",
    "interest": "Interest",
    "tax": "Taxes",
    "tax_adjustment": "Taxes",
    "tax_base": "Taxes",
    "fee": "Bank fees",
}


def suggest(
    entry: Entry,
    rules: Sequence[Rule],
    memory: CounterpartyMemory,
    *,
    type_subcategories: Mapping[str, int] = MappingProxyType({}),
    mixed: Collection[str] = (),
) -> Suggestion | None:
    """The first source that answers: `type_subcategories` (entry type → subcategory id),
    rules, memory. Rules that disagree give middle, with the rule backed by more confirmed
    entries; low memory counts as no suggestion (D-043). For a counterparty in `mixed` (names
    as `counterparty_key` gives them) memory is skipped and a rule gives middle at most, so
    its entries are never green (D-056)."""
    by_type = type_subcategories.get(entry.entry_type)
    if by_type is not None:
        return Suggestion(by_type, "type", "high", f"type: {entry.entry_type}")
    is_mixed = counterparty_key(entry.counterparty_name) in mixed
    entry_words = words(entry.counterparty_name, entry.description)
    matching = sorted(
        (rule for rule in rules if rule.word in entry_words),
        key=lambda rule: (-rule.supporting, rule.word),
    )
    if matching:
        best = matching[0]
        agree = all(rule.subcategory_id == best.subcategory_id for rule in matching)
        confidence: Confidence = "high" if agree and not is_mixed else "middle"
        return Suggestion(best.subcategory_id, "rule", confidence, f"rule: {best.word}")
    if is_mixed:
        return None
    remembered = memory.suggest(entry.counterparty_name)
    if remembered is None or remembered.confidence == "low":
        return None
    return remembered
