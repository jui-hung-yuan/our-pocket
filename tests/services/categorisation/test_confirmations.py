"""ConfirmationService: members confirm entries, blind or not; the benchmark reads them back
by booking date (D-050)."""

from datetime import date

import pytest
from sqlalchemy import select, update

from our_pocket.db.schema import ledger_entry
from our_pocket.services.categorisation import (
    ConfirmationRefused,
    ConfirmationRow,
    ConfirmationService,
)
from our_pocket.services.categorisation.baseline import TYPE_SUBCATEGORIES

pytestmark = pytest.mark.db

GROCER = "Example Market"
UNKNOWN = 999_999


def test_confirming_again_replaces_and_updates_blind(ledger, entry_ids, subcategory):
    service = ConfirmationService(ledger)
    entry_id = entry_ids(GROCER)[0]
    service.confirm(entry_id, subcategory("Groceries"), blind=True)
    service.confirm(entry_id, subcategory("Delivery"), blind=False)
    [found] = service.confirmed()
    assert (found.entry_id, found.subcategory_id, found.blind) == (
        entry_id,
        subcategory("Delivery"),
        False,
    )


def test_one_bad_row_refuses_the_whole_file(ledger, entry_ids, subcategory):
    service = ConfirmationService(ledger)
    first, second = entry_ids(GROCER)[:2]
    with pytest.raises(ConfirmationRefused) as refused:
        service.confirm_many(
            [
                ConfirmationRow(first, subcategory("Groceries")),
                ConfirmationRow(second, UNKNOWN),
                ConfirmationRow(999_999, subcategory("Groceries")),
            ],
            blind=True,
        )
    assert refused.value.problems == [
        f"entry {second}: no subcategory {UNKNOWN}",
        "entry 999999: no such entry",
    ]
    assert service.confirmed() == []


def test_confirm_many_confirms_every_row(ledger, entry_ids, subcategory):
    service = ConfirmationService(ledger)
    rows = [
        ConfirmationRow(entry_id, subcategory("Groceries")) for entry_id in entry_ids(GROCER)[:3]
    ]
    assert service.confirm_many(rows, blind=True) == 3
    assert {c.entry_id for c in service.confirmed()} == {row.entry_id for row in rows}


def test_booked_before_uses_booking_date_not_confirmation_order(ledger, entry_ids, subcategory):
    """The time split: entries booked in or after the month are unseen, even when they
    were confirmed first."""
    service = ConfirmationService(ledger)
    ids = entry_ids(GROCER)
    later, earlier = ids[-1], ids[0]
    service.confirm(later, subcategory("Groceries"), blind=True)
    service.confirm(earlier, subcategory("Groceries"), blind=True)
    cutoff = ledger.execute(
        select(ledger_entry.c.booking_date).where(ledger_entry.c.id == later)
    ).scalar_one()
    assert [c.entry_id for c in service.confirmed(booked_before=cutoff)] == [earlier]


def test_gold_set_is_blind_confirmations_only(ledger, entry_ids, subcategory):
    service = ConfirmationService(ledger)
    blind, seen = entry_ids(GROCER)[:2]
    service.confirm(blind, subcategory("Groceries"), blind=True)
    service.confirm(seen, subcategory("Groceries"), blind=False)
    assert [c.entry_id for c in service.confirmed(blind=True)] == [blind]
    assert [c.entry_id for c in service.confirmed(blind=False)] == [seen]


def test_unconfirmed_leaves_out_confirmed_and_type_suggested(ledger, entry_ids, subcategory):
    service = ConfirmationService(ledger)
    confirmed_id = entry_ids(GROCER)[0]
    service.confirm(confirmed_id, subcategory("Groceries"), blind=True)
    unconfirmed = service.unconfirmed()
    assert confirmed_id not in {entry.entry_id for entry in unconfirmed}
    assert not {entry.entry_type for entry in unconfirmed} & set(TYPE_SUBCATEGORIES)
    assert [e.booking_date for e in unconfirmed] == sorted(e.booking_date for e in unconfirmed)


def test_unconfirmed_within_booking_dates(ledger):
    entries = ConfirmationService(ledger).unconfirmed(
        booked_from=date(2025, 3, 1), booked_to=date(2025, 3, 31)
    )
    assert entries
    assert all(date(2025, 3, 1) <= e.booking_date <= date(2025, 3, 31) for e in entries)


def test_fifth_confirmation_proposes_the_rule(ledger, entry_ids, subcategory):
    service = ConfirmationService(ledger)
    ids = entry_ids(GROCER)
    assert len(ids) >= 5
    for entry_id in ids[:4]:
        assert service.confirm(entry_id, subcategory("Groceries"), blind=True) == []
    proposals = service.confirm(ids[4], subcategory("Groceries"), blind=True)
    assert "market" in {proposal.word for proposal in proposals}


def test_proposals_leave_out_words_not_in_this_entry(ledger, entry_ids, subcategory):
    service = ConfirmationService(ledger)
    for entry_id in entry_ids(GROCER)[:5]:
        service.confirm(entry_id, subcategory("Groceries"), blind=True)
    ledger.execute(
        update(ledger_entry)
        .where(ledger_entry.c.id == entry_ids("Example Bakery")[0])
        .values(description="Brot")
    )
    proposals = service.confirm(
        entry_ids("Example Bakery")[0], subcategory("Restaurants & cafés"), blind=True
    )
    assert "market" not in {proposal.word for proposal in proposals}
