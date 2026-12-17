"""Mixed counterparties (D-056): ones a member marked as paying for different things, such as
PayPal. Each entry of theirs is picked on its own: memory never suggests for them, and nothing
else suggests above middle."""

from sqlalchemy import Connection, delete, select
from sqlalchemy.dialects.postgresql import insert

from our_pocket.db.schema import DEFAULT_HOUSEHOLD, household, mixed_counterparty
from our_pocket.services.categories import CategoryService
from our_pocket.services.categorisation.counterparty_memory import counterparty_key


class MixedCounterpartyService:
    """Which counterparties a household marked mixed, by the name memory matches on."""

    def __init__(self, conn: Connection, household_name: str = DEFAULT_HOUSEHOLD) -> None:
        self.conn = conn
        self.household_name = household_name

    def keys(self) -> set[str]:
        """The marked names as memory matches them (`counterparty_key`); empty when the
        household doesn't exist yet."""
        return set(
            self.conn.execute(
                select(mixed_counterparty.c.counterparty_key)
                .join(household, household.c.id == mixed_counterparty.c.household_id)
                .where(household.c.name == self.household_name)
            ).scalars()
        )

    def mark(self, counterparty_name: str, *, mixed: bool) -> None:
        """Mark a counterparty mixed, or take the mark off. Any spelling that memory matches
        the same is the same counterparty. Marking twice is a no-op. Raises ValueError for an
        empty name and HouseholdNotFound before the household exists."""
        key = counterparty_key(counterparty_name)
        if not key:
            raise ValueError("a counterparty needs a name to be marked mixed")
        household_id = CategoryService(self.conn).household_id(self.household_name)
        if mixed:
            self.conn.execute(
                insert(mixed_counterparty)
                .values(household_id=household_id, counterparty_key=key)
                .on_conflict_do_nothing()
            )
        else:
            self.conn.execute(
                delete(mixed_counterparty).where(
                    mixed_counterparty.c.household_id == household_id,
                    mixed_counterparty.c.counterparty_key == key,
                )
            )
