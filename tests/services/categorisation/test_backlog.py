"""BacklogService: confirming history a counterparty at a time. At stake: confirming two entries
of a counterparty must turn the rest green, a pick must be blind exactly when no suggestion was
shown (the gold set, D-050), changing a pick must not move it in or out of the gold set, a
refused pick must store nothing, and an entry must show the money that moved."""

from decimal import Decimal

import pytest
from sqlalchemy import select, update

from our_pocket.db.schema import ledger_entry
from our_pocket.services.categorisation import (
    BacklogService,
    ConfirmationRefused,
    ConfirmationRow,
    ConfirmationService,
    MixedCounterpartyService,
)
from our_pocket.services.categorisation import backlog as backlog_module

pytestmark = pytest.mark.db

GROCER = "Example Market"


@pytest.fixture(autouse=True)
def nothing_shown_blind(monkeypatch):
    """Tests that need a counterparty drawn blind say so."""
    monkeypatch.setattr(backlog_module, "is_shown_blind", lambda scope, name: False)


def _month_of(ledger, entry_id) -> str:
    booked = ledger.execute(
        select(ledger_entry.c.booking_date).where(ledger_entry.c.id == entry_id)
    ).scalar_one()
    return f"{booked:%Y-%m}"


def _group(backlog, name):
    return next(g for g in backlog.groups if g.entries[0].counterparty_name == name)


def test_months_count_unconfirmed_entries_newest_first(ledger, entry_ids, subcategory):
    service = BacklogService(ledger)
    before = {m.month: m.unconfirmed for m in service.months()}
    first = entry_ids(GROCER)[0]
    ConfirmationService(ledger).confirm(first, subcategory("Groceries"), blind=True)

    months = service.months()

    assert [m.month for m in months] == sorted(before, reverse=True)
    month = _month_of(ledger, first)
    assert {m.month: m.unconfirmed for m in months}[month] == before[month] - 1


def test_a_month_groups_by_counterparty_biggest_first(ledger):
    service = BacklogService(ledger)
    backlog = service.month(service.months()[0].month)

    sizes = [len(group.entries) for group in backlog.groups]
    assert sizes == sorted(sizes, reverse=True)
    for group in backlog.groups:
        names = {(e.counterparty_name or "").lower() for e in group.entries}
        assert len(names) == 1
    named = [
        g.entries[0].counterparty_name for g in backlog.groups if g.entries[0].counterparty_name
    ]
    assert len(named) == len({name.lower() for name in named})


def test_an_entry_shows_the_money_that_moved(ledger, entry_ids, subcategory):
    """A fee or tax line keeps its money out of `amount`; the backlog showed it as 0.00."""
    service = BacklogService(ledger)
    unconfirmed, unverified, confirmed, *_ = entry_ids(GROCER)
    for entry_id in (unconfirmed, confirmed):
        ledger.execute(
            update(ledger_entry)
            .where(ledger_entry.c.id == entry_id)
            .values(amount=0, fee=Decimal("-2.50"), cash_effect=Decimal("-2.50"))
        )
    ledger.execute(  # cash meaning unverified: `amount` is all there is
        update(ledger_entry)
        .where(ledger_entry.c.id == unverified)
        .values(amount=Decimal("-7.00"), cash_effect=None)
    )
    service.confirm([ConfirmationRow(confirmed, subcategory("Groceries"))])

    for entry_id, expected in ((unconfirmed, "-2.50"), (unverified, "-7.00"), (confirmed, "-2.50")):
        shown = _group(service.month(_month_of(ledger, entry_id)), GROCER).entries
        assert next(e.amount for e in shown if e.entry_id == entry_id) == Decimal(expected)


def test_two_confirmations_turn_the_rest_of_a_counterparty_green(ledger, entry_ids, subcategory):
    service = BacklogService(ledger)
    first, second, *rest = entry_ids(GROCER)
    groceries = subcategory("Groceries")

    service.confirm([ConfirmationRow(first, groceries), ConfirmationRow(second, groceries)])

    later = service.month(_month_of(ledger, rest[-1]))
    for entry in _group(later, GROCER).entries:
        assert entry.suggestion is not None
        assert (entry.suggestion.subcategory_id, entry.suggestion.confidence) == (groceries, "high")
        assert not entry.blind


def test_a_pick_is_blind_only_when_no_suggestion_was_shown(ledger, entry_ids, subcategory):
    service = BacklogService(ledger)
    first, second, third = entry_ids(GROCER)[:3]
    groceries = subcategory("Groceries")

    service.confirm([ConfirmationRow(first, groceries)])  # nothing to suggest yet
    service.confirm([ConfirmationRow(second, groceries)])  # memory: confirmed once

    blind = {c.entry_id: c.blind for c in ConfirmationService(ledger).confirmed()}
    assert blind == {first: True, second: False}
    assert third not in blind


def test_a_counterparty_drawn_blind_hides_its_suggestion_and_is_confirmed_blind(
    ledger, entry_ids, subcategory, monkeypatch
):
    service = BacklogService(ledger)
    first, second, third = entry_ids(GROCER)[:3]
    groceries = subcategory("Groceries")
    service.confirm([ConfirmationRow(first, groceries), ConfirmationRow(second, groceries)])
    monkeypatch.setattr(backlog_module, "is_shown_blind", lambda scope, name: name == GROCER)

    entry = next(
        e
        for e in _group(service.month(_month_of(ledger, third)), GROCER).entries
        if e.entry_id == third
    )
    assert entry.suggestion is None and entry.blind

    service.confirm([ConfirmationRow(third, groceries)])
    assert {c.entry_id: c.blind for c in ConfirmationService(ledger).confirmed()}[third]


def test_a_month_shows_what_was_confirmed_in_it(ledger, entry_ids, subcategory):
    service = BacklogService(ledger)
    first, second = entry_ids(GROCER)[:2]
    groceries = subcategory("Groceries")
    service.confirm([ConfirmationRow(first, groceries)])

    entries = {
        e.entry_id: e for e in _group(service.month(_month_of(ledger, first)), GROCER).entries
    }

    assert entries[first].confirmed_subcategory_id == groceries
    assert entries[first].suggestion is None
    if second in entries:
        assert entries[second].confirmed_subcategory_id is None


def test_a_changed_pick_keeps_how_it_was_stored(ledger, entry_ids, subcategory):
    service = BacklogService(ledger)
    first, second = entry_ids(GROCER)[:2]
    groceries, delivery = subcategory("Groceries"), subcategory("Delivery")
    service.confirm([ConfirmationRow(first, groceries)])  # blind: nothing suggested yet
    service.confirm([ConfirmationRow(second, groceries)])  # memory suggested Groceries

    changed = service.confirm([ConfirmationRow(first, delivery), ConfirmationRow(second, delivery)])

    assert changed == 2
    stored = {
        c.entry_id: (c.subcategory_id, c.blind) for c in ConfirmationService(ledger).confirmed()
    }
    assert stored == {first: (delivery, True), second: (delivery, False)}


def test_a_counterparty_marked_mixed_is_never_green_until_unmarked(ledger, entry_ids, subcategory):
    service = BacklogService(ledger)
    first, second, *rest = entry_ids(GROCER)
    groceries = subcategory("Groceries")
    service.confirm([ConfirmationRow(first, groceries), ConfirmationRow(second, groceries)])
    later = _month_of(ledger, rest[-1])

    MixedCounterpartyService(ledger).mark(f"  {GROCER.upper()} ", mixed=True)  # any spelling
    group = _group(service.month(later), GROCER)
    assert group.mixed
    assert all(entry.suggestion is None for entry in group.entries)

    MixedCounterpartyService(ledger).mark(GROCER, mixed=False)
    group = _group(service.month(later), GROCER)
    assert not group.mixed
    assert all(entry.suggestion.confidence == "high" for entry in group.entries)


def test_marking_mixed_twice_is_one_mark_and_needs_a_name(ledger):
    mixed = MixedCounterpartyService(ledger)
    mixed.mark(GROCER, mixed=True)
    mixed.mark(GROCER, mixed=True)
    assert mixed.keys() == {GROCER.lower()}
    with pytest.raises(ValueError):
        mixed.mark("  ", mixed=True)


def test_one_bad_pick_confirms_nothing(ledger, entry_ids, subcategory):
    service = BacklogService(ledger)
    first, second, third = entry_ids(GROCER)[:3]
    groceries = subcategory("Groceries")
    service.confirm([ConfirmationRow(first, groceries)])
    transfer = (
        ledger.execute(
            select(ledger_entry.c.id).where(ledger_entry.c.entry_type == "space_transfer_out")
        )
        .scalars()
        .first()
    )

    with pytest.raises(ConfirmationRefused) as refused:
        service.confirm(
            [
                ConfirmationRow(second, groceries),  # fine on its own
                ConfirmationRow(transfer, groceries),
                ConfirmationRow(third, 999_999),
                ConfirmationRow(999_999, groceries),
            ]
        )

    assert refused.value.problems == [
        f"entry {transfer}: its type sets the subcategory",
        f"entry {third}: no subcategory 999999",
        "entry 999999: no such entry",
    ]
    assert [c.entry_id for c in ConfirmationService(ledger).confirmed()] == [first]


def test_a_month_must_be_year_and_month(ledger):
    with pytest.raises(ValueError):
        BacklogService(ledger).month("April")
