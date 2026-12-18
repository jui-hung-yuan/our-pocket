"""Fixtures for services over a committed ledger: the categories and the categorisation
services both confirm real entries."""

import pytest
from sqlalchemy import select

from our_pocket.db.schema import ledger_entry
from our_pocket.etl.load import BatchStore
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.services import AccountService
from our_pocket.services.categories import CategoryService
from our_pocket.synthetic import n26 as synth_n26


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
