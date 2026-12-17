"""Batches as the Imports page shows them: freshness per account (U8) and batch history (U9).

Read-only. Staged and rejected batches never make an account fresh, since nothing of theirs
reached the ledger (D-039).
"""

import math
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import Connection, func, select

from our_pocket.db.schema import BATCH_STATUSES, account, import_batch, staged_row
from our_pocket.etl.models import Institution

STALE_AFTER_DAYS = 14


@dataclass(frozen=True)
class AccountFreshness:
    account_id: int
    account: str
    institution: Institution
    last_committed_on: date | None
    days_since_commit: int | None
    data_through: date | None
    staged_count: int
    is_stale: bool


@dataclass(frozen=True)
class BatchSummary:
    batch_id: int
    account: str
    file_name: str
    status: str
    imported_on: date
    decided_on: date | None
    data_through: date | None
    row_count: int
    duplicate_count: int
    decision_note: str | None

    @property
    def new_count(self) -> int:
        return self.row_count - self.duplicate_count


def _local_date(moment: datetime | None) -> date | None:
    """The day of a stored timestamp in the server's time zone, so 23:30 counts that day."""
    return None if moment is None else moment.astimezone().date()


class BatchService:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def freshness(self, today: date) -> list[AccountFreshness]:
        """One per account: stale first, then the longest since a commit."""
        committed = import_batch.c.status == "committed"
        batches = (
            select(
                import_batch.c.account_id,
                func.max(import_batch.c.decided_at).filter(committed).label("last_committed_at"),
                func.count().filter(import_batch.c.status == "staged").label("staged_count"),
            )
            .group_by(import_batch.c.account_id)
            .subquery()
        )
        booked = (
            select(
                import_batch.c.account_id,
                func.max(staged_row.c.booking_date).label("data_through"),
            )
            .join(staged_row, staged_row.c.batch_id == import_batch.c.id)
            .where(committed)
            .group_by(import_batch.c.account_id)
            .subquery()
        )
        rows = self.conn.execute(
            select(
                account.c.id,
                account.c.name,
                account.c.institution,
                batches.c.last_committed_at,
                batches.c.staged_count,
                booked.c.data_through,
            )
            .outerjoin(batches, batches.c.account_id == account.c.id)
            .outerjoin(booked, booked.c.account_id == account.c.id)
            .order_by(account.c.name)
        ).all()

        freshness = []
        for row in rows:
            last_committed_on = _local_date(row.last_committed_at)
            days = None if last_committed_on is None else (today - last_committed_on).days
            freshness.append(
                AccountFreshness(
                    account_id=row.id,
                    account=row.name,
                    institution=Institution(row.institution),
                    last_committed_on=last_committed_on,
                    days_since_commit=days,
                    data_through=row.data_through,
                    staged_count=row.staged_count or 0,
                    is_stale=days is None or days > STALE_AFTER_DAYS,
                )
            )
        never = math.inf  # never committed: longer ago than any commit
        return sorted(
            freshness,
            key=lambda f: (
                not f.is_stale,
                -(never if f.days_since_commit is None else f.days_since_commit),
            ),
        )

    def history(self, status: str | None = None) -> list[BatchSummary]:
        """Every batch, or those in `status`, newest first."""
        if status is not None and status not in BATCH_STATUSES:
            raise ValueError(f"unknown batch status {status!r}; known: {', '.join(BATCH_STATUSES)}")
        rows_by_batch = (
            select(
                staged_row.c.batch_id,
                func.max(staged_row.c.booking_date).label("data_through"),
                func.count(staged_row.c.duplicate_of).label("duplicate_count"),
            )
            .group_by(staged_row.c.batch_id)
            .subquery()
        )
        query = (
            select(
                import_batch.c.id,
                account.c.name.label("account_name"),
                import_batch.c.file_name,
                import_batch.c.status,
                import_batch.c.created_at,
                import_batch.c.decided_at,
                import_batch.c.row_count,
                import_batch.c.decision_note,
                rows_by_batch.c.data_through,
                rows_by_batch.c.duplicate_count,
            )
            .join(account, account.c.id == import_batch.c.account_id)
            .outerjoin(rows_by_batch, rows_by_batch.c.batch_id == import_batch.c.id)
            .order_by(import_batch.c.id.desc())
        )
        if status is not None:
            query = query.where(import_batch.c.status == status)
        return [
            BatchSummary(
                batch_id=row.id,
                account=row.account_name,
                file_name=row.file_name,
                status=row.status,
                imported_on=row.created_at.astimezone().date(),
                decided_on=_local_date(row.decided_at),
                data_through=row.data_through,
                row_count=row.row_count,
                duplicate_count=row.duplicate_count or 0,
                decision_note=row.decision_note,
            )
            for row in self.conn.execute(query)
        ]
