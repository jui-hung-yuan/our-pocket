from datetime import date
from itertools import count

import pytest

from our_pocket.services.categorisation.models import ConfirmedEntry, Entry


@pytest.fixture
def entry():
    """Builds an unconfirmed card payment; each gets a new id."""
    ids = count(1)

    def build(
        counterparty_name: str | None,
        description: str | None = None,
        *,
        entry_type: str = "card_payment",
        booked: date = date(2026, 1, 15),
    ) -> Entry:
        return Entry(next(ids), booked, entry_type, counterparty_name, description)

    return build


@pytest.fixture
def confirmed():
    """Builds a blind confirmed card payment; each gets a new id."""
    ids = count(1)

    def build(
        counterparty_name: str | None,
        subcategory_id: int,
        description: str | None = None,
        *,
        booked: date = date(2026, 1, 15),
    ) -> ConfirmedEntry:
        return ConfirmedEntry(
            next(ids), booked, "card_payment", counterparty_name, description, subcategory_id, True
        )

    return build
