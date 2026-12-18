"""The backlog: committed entries no member has confirmed, a month at a time and grouped by
counterparty, so years of history are confirmed a merchant at a time (D-054). Picks are
confirmed at once: the entries are already in the ledger. A month also shows what was confirmed
in it, so a pick can be changed (D-055)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Connection, select

from our_pocket.db.schema import account, confirmation, ledger_entry
from our_pocket.services.categories import CategoryService
from our_pocket.services.categorisation.baseline import TYPE_SUBCATEGORIES
from our_pocket.services.categorisation.blind_sample import is_shown_blind
from our_pocket.services.categorisation.confirmations import (
    CASH_EFFECT_OR_AMOUNT,
    ConfirmationRefused,
    ConfirmationRow,
    ConfirmationService,
)
from our_pocket.services.categorisation.counterparty_memory import counterparty_key
from our_pocket.services.categorisation.mixed_counterparties import MixedCounterpartyService
from our_pocket.services.categorisation.models import Suggestion
from our_pocket.services.categorisation.suggestions import SuggestionService


@dataclass(frozen=True)
class BacklogMonth:
    """A month with unconfirmed entries, and how many."""

    month: str  # "2026-04"
    unconfirmed: int


@dataclass(frozen=True)
class BacklogEntry:
    """An entry of the month. Unconfirmed: `suggestion` is None when nothing answers or its
    counterparty is shown blind this month, and `blind` says a pick on it is stored blind.
    Confirmed: `confirmed_subcategory_id` is set, there is no suggestion, and `blind` is how
    it was stored."""

    entry_id: int
    booking_date: date
    account: str
    counterparty_name: str | None
    description: str | None
    amount: Decimal
    suggestion: Suggestion | None
    blind: bool
    confirmed_subcategory_id: int | None = None


@dataclass(frozen=True)
class CounterpartyGroup:
    """A month's entries of one counterparty (names matched as memory matches them), oldest
    first. Entries without a name are a group each. `mixed`: a member marked the counterparty
    as paying for different things (D-056)."""

    name: str
    entries: tuple[BacklogEntry, ...]
    mixed: bool = False


@dataclass(frozen=True)
class MonthBacklog:
    """One month's entries a member confirms, confirmed or not, the biggest group first."""

    month: str
    groups: tuple[CounterpartyGroup, ...]


def _scope(booking_date: date) -> str:
    return f"month:{booking_date:%Y-%m}"


def _month_range(month: str) -> tuple[date, date]:
    """First and last day of "YYYY-MM"; ValueError for anything else."""
    first = date.fromisoformat(f"{month}-01")
    following = date(first.year + first.month // 12, first.month % 12 + 1, 1)
    return first, date.fromordinal(following.toordinal() - 1)


class BacklogService:
    """Committed entries no member has confirmed, by month, and confirming or changing them."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn
        self.confirmations = ConfirmationService(conn)

    def months(self) -> list[BacklogMonth]:
        """Months with unconfirmed entries, newest first. Entries whose type sets the
        subcategory are never in the backlog."""
        counts: dict[str, int] = {}
        for entry in self.confirmations.unconfirmed():
            month = f"{entry.booking_date:%Y-%m}"
            counts[month] = counts.get(month, 0) + 1
        return [BacklogMonth(month, counts[month]) for month in sorted(counts, reverse=True)]

    def month(self, month: str) -> MonthBacklog:
        """The month's entries by counterparty: unconfirmed ones with today's suggestions
        (D-051), confirmed ones with their subcategory. Raises ValueError unless `month` is
        "YYYY-MM"."""
        first, last = _month_range(month)
        unconfirmed = self.confirmations.unconfirmed(booked_from=first, booked_to=last)
        suggestions = SuggestionService(self.conn).suggest_entries(unconfirmed)
        entries = self._confirmed_between(first, last)
        for entry in unconfirmed:
            suggestion = suggestions[entry.entry_id]
            if is_shown_blind(_scope(entry.booking_date), entry.counterparty_name):
                suggestion = None
            entries.append(
                BacklogEntry(
                    entry_id=entry.entry_id,
                    booking_date=entry.booking_date,
                    account=entry.account,
                    counterparty_name=entry.counterparty_name,
                    description=entry.description,
                    amount=entry.amount,
                    suggestion=suggestion,
                    blind=suggestion is None,
                )
            )
        entries.sort(key=lambda shown: (shown.booking_date, shown.entry_id))
        groups: dict[str, list[BacklogEntry]] = {}
        for shown in entries:
            key = counterparty_key(shown.counterparty_name) or f"entry:{shown.entry_id}"
            groups.setdefault(key, []).append(shown)
        ordered = sorted(groups.items(), key=lambda item: -len(item[1]))
        mixed = MixedCounterpartyService(self.conn).keys()
        return MonthBacklog(
            month,
            tuple(
                CounterpartyGroup(
                    grouped[0].counterparty_name or grouped[0].description or "No counterparty",
                    tuple(grouped),
                    mixed=key in mixed,
                )
                for key, grouped in ordered
            ),
        )

    def _confirmed_between(self, first: date, last: date) -> list[BacklogEntry]:
        rows = self.conn.execute(
            select(
                ledger_entry.c.id,
                ledger_entry.c.booking_date,
                account.c.name,
                ledger_entry.c.counterparty_name,
                ledger_entry.c.description,
                CASH_EFFECT_OR_AMOUNT,
                confirmation.c.blind,
                confirmation.c.subcategory_id,
            )
            .select_from(
                ledger_entry.join(account, account.c.id == ledger_entry.c.account_id).join(
                    confirmation, confirmation.c.ledger_entry_id == ledger_entry.c.id
                )
            )
            .where(
                ledger_entry.c.booking_date.between(first, last),
                ledger_entry.c.entry_type.not_in(TYPE_SUBCATEGORIES),
            )
        )
        return [
            BacklogEntry(
                entry_id, booked, account_name, name, description, amount, None, blind, picked
            )
            for entry_id, booked, account_name, name, description, amount, blind, picked in rows
        ]

    def confirm(self, rows: Sequence[ConfirmationRow]) -> int:
        """Confirm backlog entries, or change what was confirmed. A new confirmation is blind
        when the backlog shows it no suggestion now; a changed one keeps how it was stored. All
        or none: an unknown entry or subcategory, or an entry settled by its type, refuses
        them all (ConfirmationRefused). Returns how many were confirmed or changed."""
        entry_ids = {row.entry_id for row in rows}
        found = {
            entry_id: (booking_date, entry_type, name, stored_blind)
            for entry_id, booking_date, entry_type, name, stored_blind in self.conn.execute(
                select(
                    ledger_entry.c.id,
                    ledger_entry.c.booking_date,
                    ledger_entry.c.entry_type,
                    ledger_entry.c.counterparty_name,
                    confirmation.c.blind,
                )
                .outerjoin(confirmation, confirmation.c.ledger_entry_id == ledger_entry.c.id)
                .where(ledger_entry.c.id.in_(entry_ids))
            )
        }
        subcategory_ids = set(CategoryService(self.conn).subcategory_names()) if rows else set()
        problems = []
        for row in rows:
            if row.entry_id not in found:
                problems.append(f"entry {row.entry_id}: no such entry")
            elif row.subcategory_id not in subcategory_ids:
                problems.append(f"entry {row.entry_id}: no subcategory {row.subcategory_id}")
            elif found[row.entry_id][1] in TYPE_SUBCATEGORIES:
                problems.append(f"entry {row.entry_id}: its type sets the subcategory")
        if problems:
            raise ConfirmationRefused(problems)

        suggestions = SuggestionService(self.conn).suggestions(list(found))
        blind = {
            entry_id
            for entry_id, (booked, _, name, stored_blind) in found.items()
            if stored_blind
            or (
                stored_blind is None
                and (suggestions.get(entry_id) is None or is_shown_blind(_scope(booked), name))
            )
        }
        confirmed = 0
        for is_blind in (True, False):
            batch = [row for row in rows if (row.entry_id in blind) == is_blind]
            if batch:
                confirmed += self.confirmations.confirm_many(batch, blind=is_blind)
        return confirmed
