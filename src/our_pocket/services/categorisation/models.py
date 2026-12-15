"""Data passed between the suggesters and the services. How it's stored is in db/schema.py;
these are shaped for the code: a few ledger columns, a join, a computed count."""

from dataclasses import dataclass
from datetime import date
from typing import Literal

Confidence = Literal["high", "middle", "low"]
Source = Literal["type", "rule", "memory"]


@dataclass(frozen=True)
class Entry:
    """The ledger entry fields a suggester reads."""

    entry_id: int
    booking_date: date
    entry_type: str
    counterparty_name: str | None
    description: str | None


@dataclass(frozen=True)
class ConfirmedEntry(Entry):
    """An entry with the subcategory a member confirmed. Blind: confirmed with no suggestion
    on screen, so the benchmark can trust it (D-050)."""

    subcategory_id: int
    blind: bool


@dataclass(frozen=True)
class Suggestion:
    """A subcategory offered for an unconfirmed entry, and why (`reason`, for the screen)."""

    subcategory_id: int
    source: Source
    confidence: Confidence
    reason: str


@dataclass(frozen=True)
class Rule:
    """A word → a subcategory. `supporting`: confirmed entries with the word in that
    subcategory, which settles disagreeing rules."""

    word: str
    subcategory_id: int
    supporting: int
