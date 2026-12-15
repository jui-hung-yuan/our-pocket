from datetime import date
from itertools import count

import pytest
from sqlalchemy import select

from our_pocket.db.schema import ledger_entry
from our_pocket.etl.load import BatchStore
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.services import AccountService
from our_pocket.services.categorisation import CategoryService
from our_pocket.services.categorisation.models import ConfirmedEntry, Entry
from our_pocket.synthetic import n26 as synth_n26


@pytest.fixture
def entry():
    """Builds an unconfirmed card payment; each gets a new id."""
    ids = count(1)

    def build(
        counterparty_name: str | None,
        description: str | None = None,
        *,
        entry_type: str = "card_payment",
        booked: date = date(2026, 1, 15),
    ) -> Entry:
        return Entry(next(ids), booked, entry_type, counterparty_name, description)

    return build


@pytest.fixture
def confirmed():
    """Builds a blind confirmed card payment; each gets a new id."""
    ids = count(1)

    def build(
        counterparty_name: str | None,
        subcategory_id: int,
        description: str | None = None,
        *,
        booked: date = date(2026, 1, 15),
    ) -> ConfirmedEntry:
        return ConfirmedEntry(
            next(ids), booked, "card_payment", counterparty_name, description, subcategory_id, True
        )

    return build


@pytest.fixture
def ledger(conn, synthetic_n26):
    """The synthetic N26 export committed for every space, and the starter list seeded."""
    accounts = AccountService(conn)
    for i, space in enumerate(synth_n26.SPACES):
        account = accounts.add(f"N26 {i}", "n26", owner="Alex", export_account_name=space)
        batch_id = ImportPipeline(conn).run(synthetic_n26.to_csv_bytes(space), f"{i}.csv", account)
        BatchStore(conn).commit(batch_id, accept_warnings=True)
    CategoryService(conn).add_starter_list()
    return conn


@pytest.fixture
def entry_ids(ledger):
    """Ledger entry ids by counterparty name, oldest booking first."""

    def find(counterparty_name: str) -> list[int]:
        return list(
            ledger.execute(
                select(ledger_entry.c.id)
                .where(ledger_entry.c.counterparty_name == counterparty_name)
                .order_by(ledger_entry.c.booking_date, ledger_entry.c.id)
            ).scalars()
        )

    return find


@pytest.fixture
def subcategory(ledger):
    """A starter-list subcategory's id, by name."""
    return CategoryService(ledger).subcategory_id
