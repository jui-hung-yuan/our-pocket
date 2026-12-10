"""Suggestions for unconfirmed entries, worked out on read from current confirmations and
accepted rules; never stored (D-051)."""

from collections.abc import Collection

from sqlalchemy import Connection, select

from our_pocket.db.schema import category_rule, ledger_entry, subcategory
from our_pocket.services.categorisation.baseline import suggest
from our_pocket.services.categorisation.confirmations import ConfirmationService
from our_pocket.services.categorisation.counterparty_memory import CounterpartyMemory
from our_pocket.services.categorisation.entry_words import words
from our_pocket.services.categorisation.models import ConfirmedEntry, Entry, Rule, Suggestion


class SuggestionService:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def suggestions(self, entry_ids: Collection[int]) -> dict[int, Suggestion | None]:
        """The baseline's suggestion for each entry; None for a confirmed entry or when
        nothing answers."""
        confirmed = ConfirmationService(self.conn).confirmed()
        memory = CounterpartyMemory.learn(confirmed)
        rules = accepted_rules(self.conn, confirmed)
        confirmed_ids = {entry.entry_id for entry in confirmed}
        rows = self.conn.execute(
            select(
                ledger_entry.c.id,
                ledger_entry.c.booking_date,
                ledger_entry.c.entry_type,
                ledger_entry.c.counterparty_name,
                ledger_entry.c.description,
            ).where(ledger_entry.c.id.in_(entry_ids))
        )
        return {
            entry.entry_id: None
            if entry.entry_id in confirmed_ids
            else suggest(entry, rules, memory)
            for entry in (Entry(*row) for row in rows)
        }


def accepted_rules(conn: Connection, confirmed: Collection[ConfirmedEntry]) -> list[Rule]:
    """Accepted rules, each with the confirmed entries that back it: the word in them and
    their subcategory the rule's."""
    accepted = conn.execute(
        select(category_rule.c.word, subcategory.c.name)
        .join(subcategory, subcategory.c.id == category_rule.c.subcategory_id)
        .where(category_rule.c.status == "accepted")
        .order_by(category_rule.c.word)
    ).all()
    entry_words = [(words(e.counterparty_name, e.description), e.subcategory) for e in confirmed]
    return [
        Rule(
            word,
            name,
            sum(1 for found, confirmed_as in entry_words if word in found and confirmed_as == name),
        )
        for word, name in accepted
    ]
