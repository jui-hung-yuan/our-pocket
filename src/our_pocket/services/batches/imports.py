"""Importing an export from the app (U10): the same pipeline as `our-pocket import`."""

from dataclasses import dataclass

from sqlalchemy import Connection

from our_pocket.etl.load import BatchStore
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.services.accounts import AccountService


@dataclass(frozen=True)
class ImportResult:
    """The batch an import made. `refusal`: why it was rejected at intake, else None."""

    batch_id: int
    status: str
    refusal: str | None


class ImportService:
    """Stages an export uploaded in the app, as the CLI import does (U10)."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def import_file(self, account_id: int, file_name: str, content: bytes) -> ImportResult:
        """Stage `content` into the account; never touches the ledger. A file of an unknown
        schema or another institution still makes a batch, rejected at intake, with the
        reason in `refusal`. Raises AccountNotFound, DuplicateFile when the same bytes are
        already a staged or committed batch of the account, and ExtractionError when the
        file can't be read as rows."""
        account = AccountService(self.conn).get_by_id(account_id)
        batch_id = ImportPipeline(self.conn).run(content, file_name, account)
        report = BatchStore(self.conn).report(batch_id)
        refusal = None
        if report.status == "rejected":
            refusal = "; ".join(f["message"] for f in report.flags if f["line_number"] is None)
        return ImportResult(batch_id, report.status, refusal)
