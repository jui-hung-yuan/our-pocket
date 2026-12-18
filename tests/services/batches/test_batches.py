"""Freshness per account and batch history: what the Imports page shows (U8, U9, D-039)."""

from dataclasses import replace
from datetime import date, datetime, time, timedelta

import pytest
from sqlalchemy import func, select, update

from our_pocket.db.schema import import_batch, staged_row
from our_pocket.etl.load import BatchStore
from our_pocket.etl.models import Account
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.services import AccountService, BatchService

pytestmark = pytest.mark.db

TODAY = date(2026, 12, 8)


def _import(conn, account: Account, content: bytes, name: str = "export.csv") -> int:
    return ImportPipeline(conn).run(content, name, account)


def _at_noon(day: date) -> datetime:
    return datetime.combine(day, time(12)).astimezone()


def _commit_on(conn, batch_id: int, day: date) -> None:
    BatchStore(conn).commit(batch_id, accept_warnings=True)
    conn.execute(
        update(import_batch).where(import_batch.c.id == batch_id).values(decided_at=_at_noon(day))
    )


def _last_booking_date(conn, batch_id: int) -> date:
    return conn.execute(
        select(func.max(staged_row.c.booking_date)).where(staged_row.c.batch_id == batch_id)
    ).scalar_one()


def _freshness_of(conn, name: str, today: date = TODAY):
    return next(f for f in BatchService(conn).freshness(today) if f.account == name)


def test_fresh_at_14_days_stale_at_15(conn, tr_account, synthetic):
    batch_id = _import(conn, tr_account, synthetic.to_csv_bytes())
    _commit_on(conn, batch_id, TODAY)

    at_14 = _freshness_of(conn, "TR Depot", TODAY + timedelta(days=14))
    assert (at_14.is_stale, at_14.days_since_commit) == (False, 14)
    at_15 = _freshness_of(conn, "TR Depot", TODAY + timedelta(days=15))
    assert (at_15.is_stale, at_15.days_since_commit) == (True, 15)


def test_staged_and_rejected_batches_dont_refresh(conn, tr_account, synthetic):
    rejected = _import(conn, tr_account, synthetic.to_csv_bytes())
    BatchStore(conn).reject(rejected, "wrong account")
    _import(conn, tr_account, synthetic.to_csv_bytes())

    freshness = _freshness_of(conn, "TR Depot")
    assert freshness.is_stale
    assert freshness.last_committed_on is None
    assert freshness.days_since_commit is None
    assert freshness.data_through is None
    assert freshness.staged_count == 1


def test_commit_counts_from_decided_at_not_import(conn, tr_account, synthetic):
    batch_id = _import(conn, tr_account, synthetic.to_csv_bytes())
    conn.execute(
        update(import_batch)
        .where(import_batch.c.id == batch_id)
        .values(created_at=_at_noon(TODAY - timedelta(days=20)))
    )
    _commit_on(conn, batch_id, TODAY)

    freshness = _freshness_of(conn, "TR Depot")
    assert (freshness.days_since_commit, freshness.last_committed_on) == (0, TODAY)
    assert not freshness.is_stale


def test_data_through_ignores_uncommitted_batches(conn, tr_account, synthetic):
    shorter = replace(synthetic, rows=synthetic.rows[:-5])
    committed = _import(conn, tr_account, shorter.to_csv_bytes(), "older.csv")
    _commit_on(conn, committed, TODAY)
    staged = _import(conn, tr_account, synthetic.to_csv_bytes(), "newer.csv")
    assert _last_booking_date(conn, staged) > _last_booking_date(conn, committed)

    assert _freshness_of(conn, "TR Depot").data_through == _last_booking_date(conn, committed)


def test_stale_accounts_first(conn, synthetic):
    # Names sort the opposite way, so only the freshness order can put them right.
    accounts = AccountService(conn)
    recent = accounts.add("A recent", "trade_republic", owner="Alex")
    old = accounts.add("B old", "trade_republic", owner="Alex")
    accounts.add("C never", "trade_republic", owner="Alex")
    for account, day in ((recent, TODAY - timedelta(days=2)), (old, TODAY - timedelta(days=30))):
        _commit_on(conn, _import(conn, account, synthetic.to_csv_bytes()), day)

    assert [f.account for f in BatchService(conn).freshness(TODAY)] == [
        "C never",
        "B old",
        "A recent",
    ]


def test_no_accounts(conn):
    assert BatchService(conn).freshness(TODAY) == []
    assert BatchService(conn).history() == []


def test_history_newest_first_and_filtered(conn, tr_account, synthetic):
    first = _import(conn, tr_account, synthetic.to_csv_bytes(), "first.csv")
    BatchStore(conn).reject(first, "wrong account")
    second = _import(conn, tr_account, synthetic.to_csv_bytes(), "second.csv")
    _commit_on(conn, second, TODAY)
    third = _import(conn, tr_account, replace(synthetic, rows=synthetic.rows[:-1]).to_csv_bytes())

    batches = BatchService(conn)
    assert [b.batch_id for b in batches.history()] == [third, second, first]
    assert [b.batch_id for b in batches.history("staged")] == [third]


def test_history_counts_new_rows(conn, tr_account, synthetic):
    older = replace(synthetic, rows=synthetic.rows[:-1])
    _commit_on(conn, _import(conn, tr_account, older.to_csv_bytes(), "older.csv"), TODAY)
    overlapping = _import(conn, tr_account, synthetic.to_csv_bytes())

    summary = next(b for b in BatchService(conn).history() if b.batch_id == overlapping)
    assert summary.row_count == len(synthetic.rows)
    assert summary.duplicate_count == len(synthetic.rows) - 1
    assert summary.new_count == 1
    assert summary.data_through == _last_booking_date(conn, overlapping)
    assert summary.account == "TR Depot"


def test_rejected_at_intake_has_no_rows(conn, tr_account):
    batch_id = _import(conn, tr_account, b"foo,bar\n1,2\n", "unknown.csv")

    summary = BatchService(conn).history()[0]
    assert summary.batch_id == batch_id
    assert summary.status == "rejected"
    assert summary.data_through is None
    assert summary.new_count == 0
    assert summary.decision_note is not None
    assert summary.decision_note.startswith("rejected at intake")


def test_unknown_status_is_refused(conn):
    with pytest.raises(ValueError, match="done"):
        BatchService(conn).history("done")
