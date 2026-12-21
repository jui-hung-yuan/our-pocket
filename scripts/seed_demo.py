"""Fill an empty, migrated database with synthetic data only: input for `make app-demo`.

Every committed file under data/synthetic/ goes in and is committed, except N26's mixed export,
which stays staged so Review has a batch to show. Accounts are named `... Demo`, so an agent can
tell this database from a real one (D-059). Refuses a database that already has accounts.
"""

from pathlib import Path

from our_pocket.db import get_engine
from our_pocket.etl.load import BatchStore
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.services import AccountNotFound, AccountService
from our_pocket.services.categories import CategoryService
from our_pocket.synthetic import n26 as synth_n26

SYNTHETIC = Path(__file__).resolve().parents[1] / "data" / "synthetic"

# (account name, institution, export name, file, commit?)
DEMO_IMPORTS = (
    ("TR Demo", "trade_republic", None, "trade_republic/transactions_seed42.csv", True),
    ("N26 Main Demo", "n26", synth_n26.MAIN, "n26/main_seed42.csv", True),
    ("N26 Shared Demo", "n26", synth_n26.SHARED, "n26/shared_seed42.csv", True),
    ("N26 Savings Demo", "n26", synth_n26.SAVINGS, "n26/savings_seed42.csv", True),
    ("N26 Main Demo", "n26", synth_n26.MAIN, "n26/main_mixed_seed42.csv", False),
)


def seed_demo() -> None:
    """Add the demo accounts, the starter categories and every synthetic file.

    Raises RuntimeError when the database already has accounts, so a real database is never
    mixed with demo rows.
    """
    with get_engine().begin() as conn:
        accounts = AccountService(conn)
        if accounts.list_accounts():
            raise RuntimeError("database already has accounts; seed_demo needs an empty one")
        CategoryService(conn).add_starter_list()
        store = BatchStore(conn)
        for name, institution, export_name, file, commit in DEMO_IMPORTS:
            try:
                account = accounts.get(name)
            except AccountNotFound:
                account = accounts.add(
                    name, institution, owner="Alex", export_account_name=export_name
                )
            batch_id = ImportPipeline(conn).run_path(SYNTHETIC / file, account)
            if commit:
                store.commit(batch_id, accept_warnings=True)


if __name__ == "__main__":
    seed_demo()
    print("demo data loaded")
