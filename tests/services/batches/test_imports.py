"""ImportService: a file imported from the app is staged like one from the CLI, and a refused
one says why, so the screen can tell the member what to do."""

import pytest

from our_pocket.services import AccountService
from our_pocket.services.batches import DuplicateFile, ImportService

pytestmark = pytest.mark.db


def test_a_known_export_is_staged(conn, tr_account, synthetic):
    result = ImportService(conn).import_file(tr_account.id, "export.csv", synthetic.to_csv_bytes())
    assert (result.status, result.refusal) == ("staged", None)


def test_an_unknown_schema_is_rejected_with_the_reason(conn, tr_account):
    result = ImportService(conn).import_file(tr_account.id, "other.csv", b"when;what\n1;2\n")
    assert result.status == "rejected"
    assert result.refusal  # the diff against the closest known schema


def test_another_institutions_export_is_rejected_with_the_reason(conn, synthetic):
    n26 = AccountService(conn).add("N26 Main", "n26", owner="Alex", export_account_name="Alex")
    result = ImportService(conn).import_file(n26.id, "tr.csv", synthetic.to_csv_bytes())
    assert result.status == "rejected"
    assert "trade_republic" in (result.refusal or "")


def test_the_same_file_twice_is_refused(conn, tr_account, synthetic):
    service = ImportService(conn)
    service.import_file(tr_account.id, "export.csv", synthetic.to_csv_bytes())
    with pytest.raises(DuplicateFile):
        service.import_file(tr_account.id, "again.csv", synthetic.to_csv_bytes())
