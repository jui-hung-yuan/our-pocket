"""ReviewService: a staged batch's new rows with suggestions, committed with the picks made on
them (U11). What is at stake: a pick landing on the wrong entry, a pick stored as blind when a
suggestion was on screen (it would leak into the gold set, D-050), and a commit that half
happens."""

import pytest
from sqlalchemy import select

from our_pocket.db.schema import import_batch, ledger_entry
from our_pocket.etl.load import BatchStore, CommitBlocked
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.services import AccountService
from our_pocket.services.batches import ReviewRefused, ReviewService, RowPick
from our_pocket.services.batches import review as review_module
from our_pocket.services.categories import CategoryService
from our_pocket.services.categorisation import ConfirmationRow, ConfirmationService
from our_pocket.synthetic import n26 as synth_n26

pytestmark = pytest.mark.db

ENERGY = "Example Energy AG"
BAKERY = "Example Bakery"
FIRST_MONTHS = 3


@pytest.fixture(autouse=True)
def nothing_shown_blind(monkeypatch):
    """Batch ids differ from run to run, and with them which counterparties are drawn blind;
    tests that need one blind say so."""
    monkeypatch.setattr(review_module, "is_shown_blind", lambda scope, name: False)


@pytest.fixture
def main(conn):
    CategoryService(conn).add_starter_list()
    return AccountService(conn).add(
        "N26 Main", "n26", owner="Alex", export_account_name=synth_n26.MAIN
    )


@pytest.fixture
def subcategory(conn, main):
    return CategoryService(conn).subcategory_id


@pytest.fixture
def batch_id(conn, main, synthetic_n26, subcategory):
    """The first months committed, their energy bills confirmed as Utilities; then the whole
    export staged, so its first months are already in the ledger."""
    store = BatchStore(conn)
    first = ImportPipeline(conn).run(
        synthetic_n26.to_csv_bytes(synth_n26.MAIN, FIRST_MONTHS), "first.csv", main
    )
    store.commit(first, accept_warnings=True)
    energy_bills = conn.execute(
        select(ledger_entry.c.id).where(ledger_entry.c.counterparty_name == ENERGY)
    ).scalars()
    utilities = subcategory("Utilities (power/gas/water)")
    ConfirmationService(conn).confirm_many(
        [ConfirmationRow(entry_id, utilities) for entry_id in energy_bills], blind=True
    )
    return ImportPipeline(conn).run(synthetic_n26.to_csv_bytes(synth_n26.MAIN), "all.csv", main)


def _rows_of(review, counterparty_name):
    return [row for row in review.rows if row.counterparty_name == counterparty_name]


def _status(conn, batch_id) -> str:
    return conn.execute(
        select(import_batch.c.status).where(import_batch.c.id == batch_id)
    ).scalar_one()


def test_lists_new_rows_and_only_counts_those_already_in_the_ledger(conn, batch_id, synthetic_n26):
    review = ReviewService(conn).review(batch_id)

    first = len(synthetic_n26.space_rows(synth_n26.MAIN, FIRST_MONTHS))
    assert review.duplicate_count == first
    assert len(review.rows) == len(synthetic_n26.space_rows(synth_n26.MAIN)) - first
    assert all(row.raw["partner name"] == (row.counterparty_name or "") for row in review.rows)


def test_suggests_from_confirmed_entries(conn, batch_id, subcategory):
    review = ReviewService(conn).review(batch_id)

    shown = [row for row in _rows_of(review, ENERGY) if not row.blind]
    assert shown, "every energy bill shown blind: the test learns nothing"
    for row in shown:
        assert row.suggestion is not None
        assert row.suggestion.subcategory_id == subcategory("Utilities (power/gas/water)")
        assert (row.suggestion.source, row.suggestion.confidence) == ("memory", "high")
    # Never confirmed: nothing to suggest, so a pick would be blind.
    assert all(row.suggestion is None and row.blind for row in _rows_of(review, BAKERY))


def test_rows_whose_type_sets_the_subcategory_cant_be_picked(conn, batch_id):
    review = ReviewService(conn).review(batch_id)

    transfers = [row for row in review.rows if row.entry_type == "space_transfer_out"]
    assert transfers
    for row in transfers:
        assert not row.confirmable and not row.blind
        assert row.suggestion is not None and row.suggestion.source == "type"


def test_commit_confirms_each_pick_on_the_entry_its_row_became(conn, batch_id, subcategory):
    service = ReviewService(conn)
    review = service.review(batch_id)
    bakery = _rows_of(review, BAKERY)[0]
    energy = next(row for row in _rows_of(review, ENERGY) if not row.blind)
    picks = [
        RowPick(bakery.staged_row_id, subcategory("Restaurants & cafés")),
        RowPick(energy.staged_row_id, subcategory("Utilities (power/gas/water)")),
    ]

    outcome = service.commit(batch_id, accept_warnings=True, picks=picks)

    assert _status(conn, batch_id) == "committed"
    entry_of = dict(
        conn.execute(
            select(ledger_entry.c.id, ledger_entry.c.staged_row_id).where(
                ledger_entry.c.batch_id == batch_id
            )
        ).all()
    )
    confirmed = {
        entry_of[c.entry_id]: (c.subcategory_id, c.blind)
        for c in ConfirmationService(conn).confirmed()
        if c.entry_id in entry_of
    }
    assert confirmed == {
        # No suggestion was on screen: blind, so it joins the gold set.
        bakery.staged_row_id: (subcategory("Restaurants & cafés"), True),
        # Picked with the suggestion showing: not blind.
        energy.staged_row_id: (subcategory("Utilities (power/gas/water)"), False),
    }
    confirmable = sum(1 for row in review.rows if row.confirmable)
    assert (outcome.inserted, outcome.confirmed, outcome.unreviewed) == (
        len(review.rows),
        2,
        confirmable - 2,
    )


def test_a_row_shown_blind_is_confirmed_blind(conn, batch_id, subcategory, monkeypatch):
    service = ReviewService(conn)
    energy = next(r for r in _rows_of(service.review(batch_id), ENERGY) if not r.blind)
    monkeypatch.setattr(review_module, "is_shown_blind", lambda scope, name: name == ENERGY)

    [hidden] = [r for r in service.review(batch_id).rows if r.staged_row_id == energy.staged_row_id]
    assert hidden.suggestion is None and hidden.blind

    utilities = subcategory("Utilities (power/gas/water)")
    service.commit(batch_id, accept_warnings=True, picks=[RowPick(energy.staged_row_id, utilities)])
    entry_id = conn.execute(
        select(ledger_entry.c.id).where(ledger_entry.c.staged_row_id == energy.staged_row_id)
    ).scalar_one()
    [stored] = [c for c in ConfirmationService(conn).confirmed() if c.entry_id == entry_id]
    assert stored.blind


def test_one_bad_pick_refuses_the_whole_commit(conn, batch_id, subcategory):
    service = ReviewService(conn)
    review = service.review(batch_id)
    before = ConfirmationService(conn).confirmed()
    transfer = next(row for row in review.rows if not row.confirmable)
    bakery = _rows_of(review, BAKERY)
    groceries = subcategory("Groceries")
    picks = [
        RowPick(bakery[0].staged_row_id, groceries),  # fine on its own
        RowPick(transfer.staged_row_id, groceries),
        RowPick(bakery[1].staged_row_id, 999_999),
        RowPick(1, groceries),  # a row of the first batch
    ]

    with pytest.raises(ReviewRefused) as refused:
        service.commit(batch_id, accept_warnings=True, picks=picks)

    assert refused.value.problems == [
        f"row {transfer.staged_row_id}: its type sets the subcategory",
        f"row {bakery[1].staged_row_id}: no subcategory 999999",
        f"row 1: not a new row of batch {batch_id}",
    ]
    assert _status(conn, batch_id) == "staged"
    assert ConfirmationService(conn).confirmed() == before


def test_a_blocked_commit_confirms_nothing(conn, main, synthetic_n26, subcategory):
    service = ReviewService(conn)
    # Rows of a deleted space: warnings to accept.
    batch_id = ImportPipeline(conn).run(synthetic_n26.mixed_csv_bytes(), "mixed.csv", main)
    row = _rows_of(service.review(batch_id), BAKERY)[0]

    with pytest.raises(CommitBlocked):
        service.commit(
            batch_id,
            accept_warnings=False,
            picks=[RowPick(row.staged_row_id, subcategory("Groceries"))],
        )

    assert _status(conn, batch_id) == "staged"
    assert ConfirmationService(conn).confirmed() == []


def test_reject_needs_a_reason(conn, batch_id):
    service = ReviewService(conn)
    with pytest.raises(ReviewRefused):
        service.reject(batch_id, "  ")
    assert _status(conn, batch_id) == "staged"

    service.reject(batch_id, "wrong account")
    assert _status(conn, batch_id) == "rejected"
