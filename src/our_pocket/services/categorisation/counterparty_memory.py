"""Counterparty memory (D-049): the subcategory most often confirmed for the same counterparty
name. Names match with case and runs of spaces ignored; nothing else is cleaned, so another
spelling is another counterparty."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction
from typing import Self

from our_pocket.services.categorisation.models import ConfirmedEntry, Suggestion

# High needs at least this many confirmations, nearly all in one subcategory (D-051).
HIGH_AT_LEAST = 2
HIGH_SHARE = Fraction(9, 10)


def counterparty_key(counterparty_name: str | None) -> str:
    """The name memory matches on: lowercased, runs of spaces as one; "" for no name."""
    return " ".join((counterparty_name or "").lower().split())


@dataclass
class _Counts:
    subcategories: Counter[int] = field(default_factory=Counter)
    last_booked: dict[int, date] = field(default_factory=dict)

    def most_frequent(self) -> tuple[int, int]:
        """The most confirmed subcategory; a tie goes to the most recently booked."""
        return max(
            self.subcategories.items(),
            key=lambda item: (item[1], self.last_booked[item[0]]),
        )


class CounterpartyMemory:
    def __init__(self, counts: dict[str, _Counts]) -> None:
        self._counts = counts

    @classmethod
    def learn(cls, confirmed: Iterable[ConfirmedEntry]) -> Self:
        counts: dict[str, _Counts] = {}
        for entry in confirmed:
            key = counterparty_key(entry.counterparty_name)
            if not key:
                continue
            seen = counts.setdefault(key, _Counts())
            seen.subcategories[entry.subcategory_id] += 1
            previous = seen.last_booked.get(entry.subcategory_id)
            if previous is None or entry.booking_date > previous:
                seen.last_booked[entry.subcategory_id] = entry.booking_date
        return cls(counts)

    def suggest(self, counterparty_name: str | None) -> Suggestion | None:
        """The most confirmed subcategory, low included; None for a name never confirmed."""
        seen = self._counts.get(counterparty_key(counterparty_name))
        if seen is None:
            return None
        subcategory_id, times = seen.most_frequent()
        total = seen.subcategories.total()
        if total == 1:
            return Suggestion(subcategory_id, "memory", "middle", "memory: confirmed once")
        reason = f"memory: {times} of {total}"
        if Fraction(times, total) >= HIGH_SHARE:
            return Suggestion(subcategory_id, "memory", "high", reason)
        return Suggestion(subcategory_id, "memory", "low", reason)

    def looks_mixed(self, counterparty_name: str | None) -> bool:
        """Confirmed 2+ times in different subcategories, so memory is low: a counterparty a
        member would likely mark mixed (PayPal)."""
        seen = self._counts.get(counterparty_key(counterparty_name))
        if seen is None or seen.subcategories.total() < HIGH_AT_LEAST:
            return False
        suggestion = self.suggest(counterparty_name)
        return suggestion is not None and suggestion.confidence == "low"
