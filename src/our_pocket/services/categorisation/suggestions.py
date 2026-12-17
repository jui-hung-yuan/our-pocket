"""Suggestions for unconfirmed entries, worked out on read from current confirmations and
accepted rules; never stored (D-051)."""

from collections.abc import Collection, Iterable

from sqlalchemy import Connection, select

from our_pocket.db.schema import (
    DEFAULT_HOUSEHOLD,
    category_rule,
    household,
    ledger_entry,
    subcategory,
)
from our_pocket.services.categorisation.baseline import TYPE_SUBCATEGORIES, suggest
from our_pocket.services.categorisation.confirmations import ConfirmationService
from our_pocket.services.categorisation.counterparty_memory import CounterpartyMemory
from our_pocket.services.categorisation.entry_words import words
from our_pocket.services.categorisation.mixed_counterparties import MixedCounterpartyService
from our_pocket.services.categorisation.models import ConfirmedEntry, Entry, Rule, Suggestion


class SuggestionService:
    """The baseline's suggestions for entries, from today's confirmations and accepted rules."""

    def __init__(self, conn: Connection, household_name: str = DEFAULT_HOUSEHOLD) -> None:
        self.conn = conn
        self.household_name = household_name

    def suggestions(self, entry_ids: Collection[int]) -> dict[int, Suggestion | None]:
        """The baseline's suggestion for each entry; None for a confirmed entry or when
        nothing answers."""
        confirmed_ids = {entry.entry_id for entry in ConfirmationService(self.conn).confirmed()}
        rows = self.conn.execute(
            select(
                ledger_entry.c.id,
                ledger_entry.c.booking_date,
                ledger_entry.c.entry_type,
                ledger_entry.c.counterparty_name,
                ledger_entry.c.description,
            ).where(ledger_entry.c.id.in_(entry_ids))
        )
        entries = [Entry(*row) for row in rows]
        suggested = self.suggest_entries(e for e in entries if e.entry_id not in confirmed_ids)
        return {entry.entry_id: suggested.get(entry.entry_id) for entry in entries}

    def suggest_entries(self, entries: Iterable[Entry]) -> dict[int, Suggestion | None]:
        """The baseline's suggestion for entries not in the ledger yet, such as a staged
        batch's rows under their staged row ids; keyed by `entry_id`. Learns from every
        confirmation, and checks none of its own."""
        confirmed = ConfirmationService(self.conn).confirmed()
        memory = CounterpartyMemory.learn(confirmed)
        rules = accepted_rules(self.conn, confirmed)
        type_subcategories = self.type_subcategories()
        mixed = MixedCounterpartyService(self.conn, self.household_name).keys()
        return {
            entry.entry_id: suggest(
                entry, rules, memory, type_subcategories=type_subcategories, mixed=mixed
            )
            for entry in entries
        }

    def type_subcategories(self) -> dict[str, int]:
        """Entry type → subcategory id, for the starter-list names in TYPE_SUBCATEGORIES that
        exist; a type whose subcategory was renamed or never seeded gets no suggestion."""
        rows = self.conn.execute(
            select(subcategory.c.name, subcategory.c.id)
            .join(household, household.c.id == subcategory.c.household_id)
            .where(
                household.c.name == self.household_name,
                subcategory.c.name.in_(set(TYPE_SUBCATEGORIES.values())),
            )
        )
        ids = {name: subcategory_id for name, subcategory_id in rows}
        return {
            entry_type: ids[name] for entry_type, name in TYPE_SUBCATEGORIES.items() if name in ids
        }


def accepted_rules(conn: Connection, confirmed: Collection[ConfirmedEntry]) -> list[Rule]:
    """Accepted rules, each with the confirmed entries that back it: the word in them and
    their subcategory the rule's."""
    accepted = conn.execute(
        select(category_rule.c.word, category_rule.c.subcategory_id)
        .where(category_rule.c.status == "accepted")
        .order_by(category_rule.c.word)
    ).all()
    entry_words = [(words(e.counterparty_name, e.description), e.subcategory_id) for e in confirmed]
    return [
        Rule(
            word,
            subcategory_id,
            sum(
                1
                for found, confirmed_as in entry_words
                if word in found and confirmed_as == subcategory_id
            ),
        )
        for word, subcategory_id in accepted
    ]
