"""Confirmations: a member sets an entry's subcategory, blind or with a suggestion on screen.
Blind confirmations are the gold set the benchmark scores against (D-050)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import ColumnElement, Connection, func, select
from sqlalchemy.dialects.postgresql import insert

from our_pocket.db.schema import account, category_rule, confirmation, ledger_entry, subcategory
from our_pocket.services.categorisation.baseline import TYPE_SUBCATEGORIES
from our_pocket.services.categorisation.entry_words import words
from our_pocket.services.categorisation.models import ConfirmedEntry, Entry
from our_pocket.services.categorisation.rule_proposals import RuleProposal, propose_rules

_ENTRY_COLUMNS = (
    ledger_entry.c.id,
    ledger_entry.c.booking_date,
    ledger_entry.c.entry_type,
    ledger_entry.c.counterparty_name,
    ledger_entry.c.description,
)
# An entry's cash effect, or its `amount` while that is unverified (NULL); a fee or tax line
# has `amount` 0 and its money in `fee` or `tax`.
CASH_EFFECT_OR_AMOUNT = func.coalesce(ledger_entry.c.cash_effect, ledger_entry.c.amount)
_OLDEST_FIRST = (ledger_entry.c.booking_date, ledger_entry.c.id)


@dataclass(frozen=True)
class UnconfirmedEntry(Entry):
    """An entry waiting to be confirmed, with what a member needs to see to confirm it.
    `amount` is its cash effect, or its `amount` while the cash effect is unverified, so a fee
    or tax line isn't shown as 0."""

    account: str
    amount: Decimal


@dataclass(frozen=True)
class ConfirmationRow:
    """One entry to confirm as one subcategory, as `confirm_many` takes them."""

    entry_id: int
    subcategory_id: int


class ConfirmationRefused(ValueError):
    """Nothing was confirmed: one line per row that can't be."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


class ConfirmationService:
    """Stores what members confirm and reads it back, for suggestions and the benchmark."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def confirm(self, entry_id: int, subcategory_id: int, *, blind: bool) -> list[RuleProposal]:
        """Confirm one entry, replacing an earlier confirmation. Returns the rule proposals
        whose word is in this entry, so the screen can offer them on it (U24)."""
        self.confirm_many([ConfirmationRow(entry_id, subcategory_id)], blind=blind)
        name, description = self.conn.execute(
            select(ledger_entry.c.counterparty_name, ledger_entry.c.description).where(
                ledger_entry.c.id == entry_id
            )
        ).one()
        in_entry = words(name, description)
        return [proposal for proposal in self._rule_proposals() if proposal.word in in_entry]

    def confirm_many(self, rows: Sequence[ConfirmationRow], *, blind: bool) -> int:
        """Confirm every row, or none: any unknown entry or subcategory refuses them all."""
        known_entries = set(
            self.conn.execute(
                select(ledger_entry.c.id).where(ledger_entry.c.id.in_({r.entry_id for r in rows}))
            ).scalars()
        )
        known_subcategories = set(
            self.conn.execute(
                select(subcategory.c.id).where(
                    subcategory.c.id.in_({r.subcategory_id for r in rows})
                )
            ).scalars()
        )
        problems = []
        for row in rows:
            if row.entry_id not in known_entries:
                problems.append(f"entry {row.entry_id}: no such entry")
            elif row.subcategory_id not in known_subcategories:
                problems.append(f"entry {row.entry_id}: no subcategory {row.subcategory_id}")
        if problems:
            raise ConfirmationRefused(problems)
        for row in rows:
            statement = insert(confirmation).values(
                ledger_entry_id=row.entry_id,
                subcategory_id=row.subcategory_id,
                blind=blind,
            )
            self.conn.execute(
                statement.on_conflict_do_update(
                    index_elements=[confirmation.c.ledger_entry_id],
                    set_={
                        "subcategory_id": statement.excluded.subcategory_id,
                        "blind": statement.excluded.blind,
                        "confirmed_at": func.now(),
                    },
                )
            )
        return len(rows)

    def confirmed(
        self, *, booked_before: date | None = None, blind: bool | None = None
    ) -> list[ConfirmedEntry]:
        """Confirmed entries, oldest booking first. `booked_before` is the benchmark's time
        split: it goes by booking date, never by when an entry was confirmed (D-050)."""
        conditions: list[ColumnElement[bool]] = []
        if booked_before is not None:
            conditions.append(ledger_entry.c.booking_date < booked_before)
        if blind is not None:
            conditions.append(confirmation.c.blind.is_(blind))
        stmt = (
            select(*_ENTRY_COLUMNS, confirmation.c.subcategory_id, confirmation.c.blind)
            .select_from(
                ledger_entry.join(confirmation, confirmation.c.ledger_entry_id == ledger_entry.c.id)
            )
            .where(*conditions)
        )
        return [ConfirmedEntry(*row) for row in self.conn.execute(stmt.order_by(*_OLDEST_FIRST))]

    def unconfirmed(
        self, *, booked_from: date | None = None, booked_to: date | None = None
    ) -> list[UnconfirmedEntry]:
        """Entries no member has confirmed and whose type doesn't settle them, oldest first."""
        conditions: list[ColumnElement[bool]] = [
            confirmation.c.id.is_(None),
            ledger_entry.c.entry_type.not_in(TYPE_SUBCATEGORIES),
        ]
        if booked_from is not None:
            conditions.append(ledger_entry.c.booking_date >= booked_from)
        if booked_to is not None:
            conditions.append(ledger_entry.c.booking_date <= booked_to)
        stmt = (
            select(*_ENTRY_COLUMNS, account.c.name, CASH_EFFECT_OR_AMOUNT)
            .select_from(
                ledger_entry.join(account, account.c.id == ledger_entry.c.account_id).outerjoin(
                    confirmation, confirmation.c.ledger_entry_id == ledger_entry.c.id
                )
            )
            .where(*conditions)
        )
        return [UnconfirmedEntry(*row) for row in self.conn.execute(stmt.order_by(*_OLDEST_FIRST))]

    def _rule_proposals(self) -> list[RuleProposal]:
        """As RuleService.proposals(), which imports this module, so this one stays private."""
        decided = set(self.conn.execute(select(category_rule.c.word)).scalars())
        return propose_rules(self.confirmed(), decided)
