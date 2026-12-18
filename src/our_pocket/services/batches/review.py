"""Review (U11): a staged batch's new rows, each with its flags and suggested subcategory,
then commit with the subcategories a member picked, or reject.

A staged row has no ledger entry to confirm yet, so picks are sent with the commit and
confirmed in the same transaction, on the entries the commit makes.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Connection, select

from our_pocket.db.schema import (
    account,
    import_batch,
    import_flag,
    ledger_entry,
    raw_row,
    staged_row,
)
from our_pocket.etl.load import BatchNotFound, BatchStore
from our_pocket.services.categories import CategoryService
from our_pocket.services.categorisation import (
    ConfirmationRow,
    ConfirmationService,
    SuggestionService,
)
from our_pocket.services.categorisation.baseline import TYPE_SUBCATEGORIES
from our_pocket.services.categorisation.blind_sample import is_shown_blind
from our_pocket.services.categorisation.models import Entry, Suggestion


@dataclass(frozen=True)
class RowFlag:
    """A problem import found on a row or the file: `severity` is "error" or "warning"."""

    severity: str
    code: str
    message: str
    field: str | None


@dataclass(frozen=True)
class ReviewRow:
    """A new row of the batch as read, with what the screen needs to judge it.

    `suggestion` is None when nothing answers or its counterparty is shown blind in this
    batch (`blind_sample`). `confirmable` is
    False when the entry type settles the subcategory (space transfers, buys…). `blind`: no
    suggestion is shown, so a pick on it is stored blind."""

    staged_row_id: int
    line_number: int
    booking_date: date | None
    entry_type: str | None
    counterparty_name: str | None
    description: str | None
    cash_effect: Decimal | None
    currency: str | None
    flags: tuple[RowFlag, ...]
    suggestion: Suggestion | None
    confirmable: bool
    blind: bool
    raw: dict[str, str]


@dataclass(frozen=True)
class BatchReview:
    """A batch with its new rows, file order; rows already in the ledger are only counted.
    `batch_flags` concern the whole file (rejected at intake)."""

    batch_id: int
    account_id: int
    account: str
    file_name: str
    status: str
    row_count: int
    duplicate_count: int
    batch_flags: tuple[RowFlag, ...]
    rows: tuple[ReviewRow, ...]


@dataclass(frozen=True)
class RowPick:
    """A subcategory a member picked for a staged row."""

    staged_row_id: int
    subcategory_id: int


@dataclass(frozen=True)
class CommitOutcome:
    """`unreviewed`: committed entries a member could confirm but didn't pick."""

    batch_id: int
    inserted: int
    skipped_duplicates: int
    confirmed: int
    unreviewed: int


class ReviewRefused(ValueError):
    """Nothing was committed or rejected: one line per problem."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


class ReviewService:
    """Shows a staged batch for review and commits or rejects it, picks included (U11)."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def review(self, batch_id: int) -> BatchReview:
        """The batch and its new rows, in any status; raises BatchNotFound. Suggestions are
        worked out now from today's confirmations and rules (D-051)."""
        batch = self.conn.execute(
            select(
                import_batch.c.id,
                import_batch.c.account_id,
                account.c.name,
                import_batch.c.file_name,
                import_batch.c.status,
                import_batch.c.row_count,
            )
            .join(account, account.c.id == import_batch.c.account_id)
            .where(import_batch.c.id == batch_id)
        ).one_or_none()
        if batch is None:
            raise BatchNotFound(f"no batch {batch_id}")

        flags_by_row: dict[int | None, list[RowFlag]] = {}
        for row in self.conn.execute(
            select(
                import_flag.c.staged_row_id,
                import_flag.c.severity,
                import_flag.c.code,
                import_flag.c.message,
                import_flag.c.field,
            )
            .where(import_flag.c.batch_id == batch_id, import_flag.c.severity != "info")
            .order_by(import_flag.c.id)
        ):
            flags_by_row.setdefault(row.staged_row_id, []).append(
                RowFlag(row.severity, row.code, row.message, row.field)
            )

        rows = self.conn.execute(
            select(staged_row, raw_row.c.data.label("raw"))
            .join(raw_row, raw_row.c.id == staged_row.c.raw_row_id)
            .where(staged_row.c.batch_id == batch_id)
            .order_by(staged_row.c.line_number)
        ).all()
        new_rows = [row for row in rows if row.duplicate_of is None]
        suggestions = SuggestionService(self.conn).suggest_entries(
            Entry(row.id, row.booking_date, row.entry_type, row.counterparty_name, row.description)
            for row in new_rows
            if row.entry_type is not None and row.booking_date is not None
        )

        review_rows = []
        for row in new_rows:
            confirmable = row.entry_type not in TYPE_SUBCATEGORIES
            suggestion = suggestions.get(row.id)
            if (
                confirmable
                and suggestion is not None
                and is_shown_blind(f"batch:{batch_id}", row.counterparty_name)
            ):
                suggestion = None
            review_rows.append(
                ReviewRow(
                    staged_row_id=row.id,
                    line_number=row.line_number,
                    booking_date=row.booking_date,
                    entry_type=row.entry_type,
                    counterparty_name=row.counterparty_name,
                    description=row.description,
                    cash_effect=row.cash_effect,
                    currency=row.currency,
                    flags=tuple(flags_by_row.get(row.id, ())),
                    suggestion=suggestion,
                    confirmable=confirmable,
                    blind=confirmable and suggestion is None,
                    raw=row.raw,
                )
            )
        return BatchReview(
            batch_id=batch.id,
            account_id=batch.account_id,
            account=batch.name,
            file_name=batch.file_name,
            status=batch.status,
            row_count=batch.row_count,
            duplicate_count=len(rows) - len(new_rows),
            batch_flags=tuple(flags_by_row.get(None, ())),
            rows=tuple(review_rows),
        )

    def commit(
        self, batch_id: int, *, accept_warnings: bool, picks: Sequence[RowPick]
    ) -> CommitOutcome:
        """Commit the batch, then confirm each pick on the entry its row became: blind where
        review showed no suggestion. Picks are checked first, so a bad one refuses the whole
        commit (ReviewRefused); BatchStore's rules then apply (CommitBlocked on an error, or
        a warning not accepted; InvalidBatchState unless staged). Rows not picked stay
        unreviewed. On a failure nothing is written once the caller's transaction ends."""
        review = self.review(batch_id)
        self._check_picks(review, picks)
        result = BatchStore(self.conn).commit(batch_id, accept_warnings=accept_warnings)

        entry_by_row = dict(
            self.conn.execute(
                select(ledger_entry.c.staged_row_id, ledger_entry.c.id).where(
                    ledger_entry.c.batch_id == batch_id
                )
            ).all()
        )
        blind_rows = {row.staged_row_id for row in review.rows if row.blind}
        confirmations = ConfirmationService(self.conn)
        confirmed = 0
        for blind in (True, False):
            rows = [
                ConfirmationRow(entry_by_row[pick.staged_row_id], pick.subcategory_id)
                for pick in picks
                if (pick.staged_row_id in blind_rows) == blind
                and pick.staged_row_id in entry_by_row
            ]
            if rows:
                confirmed += confirmations.confirm_many(rows, blind=blind)
        confirmable = sum(
            1 for row in review.rows if row.confirmable and row.staged_row_id in entry_by_row
        )
        return CommitOutcome(
            batch_id=batch_id,
            inserted=result.inserted,
            skipped_duplicates=result.skipped_duplicates,
            confirmed=confirmed,
            unreviewed=confirmable - confirmed,
        )

    def reject(self, batch_id: int, reason: str) -> None:
        """Reject a staged batch: none of its rows enter the ledger, and its picks are
        dropped. The reason is required (ReviewRefused); BatchNotFound, InvalidBatchState
        as BatchStore raises them."""
        if not reason.strip():
            raise ReviewRefused(["a reason is required"])
        BatchStore(self.conn).reject(batch_id, reason.strip())

    def _check_picks(self, review: BatchReview, picks: Sequence[RowPick]) -> None:
        if not picks:
            return
        rows = {row.staged_row_id: row for row in review.rows}
        subcategory_ids = set(CategoryService(self.conn).subcategory_names())
        problems = []
        for staged_row_id, times in Counter(pick.staged_row_id for pick in picks).items():
            if times > 1:
                problems.append(f"row {staged_row_id}: picked {times} times")
        for pick in picks:
            row = rows.get(pick.staged_row_id)
            if row is None:
                problems.append(
                    f"row {pick.staged_row_id}: not a new row of batch {review.batch_id}"
                )
            elif not row.confirmable:
                problems.append(f"row {pick.staged_row_id}: its type sets the subcategory")
            elif pick.subcategory_id not in subcategory_ids:
                problems.append(f"row {pick.staged_row_id}: no subcategory {pick.subcategory_id}")
        if problems:
            raise ReviewRefused(problems)
