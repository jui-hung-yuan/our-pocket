"""Categories and their subcategories (D-041): the list an entry is confirmed against."""

from dataclasses import dataclass

from sqlalchemy import Connection, insert, select

from our_pocket.db.schema import DEFAULT_HOUSEHOLD, category, household, subcategory

# D-041's starter list, in display order. Subcategory names are unique across it.
STARTER_LIST: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Housing",
        (
            "Rent",
            "Utilities (power/gas/water)",
            "Internet & phone",
            "Home insurance",
            "Furniture & household",
        ),
    ),
    ("Food", ("Groceries", "Restaurants & cafés", "Delivery")),
    ("Transport", ("Public transport", "Taxi & ride-hailing", "Car & fuel", "Bike")),
    ("Shopping", ("Clothing", "Electronics", "General / online retail")),
    ("Health", ("Pharmacy", "Doctor & therapy", "Health insurance", "Fitness")),
    ("Leisure", ("Entertainment & events", "Hobbies", "Travel & holidays")),
    ("Subscriptions", ("Streaming & media", "Software & cloud", "Memberships")),
    ("Pets", ("Food & supplies", "Vet")),
    ("Admin & fees", ("Bank fees", "Taxes", "Government & fees", "Insurance (other)")),
    ("Gifts & giving", ("Gifts", "Donations")),
    ("Income", ("Salary", "Benefits", "Interest", "Dividends", "Refunds", "Other income")),
    ("Transfers", ("Between own accounts / spaces", "To/from household member")),
    ("Investments", ("Buy", "Sell", "Savings plan")),
)


@dataclass(frozen=True)
class SubcategoryNode:
    """A subcategory as a screen lists it: the id to send back, the name to show."""

    subcategory_id: int
    name: str


@dataclass(frozen=True)
class CategoryNode:
    """A category with its subcategories, both in display order."""

    category_id: int
    name: str
    subcategories: tuple[SubcategoryNode, ...]


class SubcategoryNotFound(LookupError):
    pass


class HouseholdNotFound(LookupError):
    pass


class CategoryService:
    """The household's categories and subcategories, and turning a typed name into an id."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def add_starter_list(self, household_name: str = DEFAULT_HOUSEHOLD) -> int:
        """Add the starter list's categories and subcategories that don't exist yet; returns
        how many rows were added. The household is created if it doesn't exist."""
        household_id = self.household_id(household_name, create=True)
        existing = set(
            self.conn.execute(
                select(subcategory.c.name).where(subcategory.c.household_id == household_id)
            ).scalars()
        )
        added = 0
        for category_position, (category_name, subcategory_names) in enumerate(STARTER_LIST):
            category_id = self.conn.execute(
                select(category.c.id).where(
                    category.c.household_id == household_id, category.c.name == category_name
                )
            ).scalar_one_or_none()
            if category_id is None:
                category_id = self.conn.execute(
                    insert(category)
                    .values(
                        household_id=household_id,
                        name=category_name,
                        position=category_position,
                    )
                    .returning(category.c.id)
                ).scalar_one()
                added += 1
            for position, name in enumerate(subcategory_names):
                if name in existing:
                    continue
                self.conn.execute(
                    insert(subcategory).values(
                        household_id=household_id,
                        category_id=category_id,
                        name=name,
                        position=position,
                    )
                )
                added += 1
        return added

    def tree(self, household_name: str = DEFAULT_HOUSEHOLD) -> list[CategoryNode]:
        """Every category with its subcategories, in display order."""
        household_id = self.household_id(household_name)
        rows = self.conn.execute(
            select(category.c.id, category.c.name, subcategory.c.id, subcategory.c.name)
            .select_from(
                category.outerjoin(subcategory, subcategory.c.category_id == category.c.id)
            )
            .where(category.c.household_id == household_id)
            .order_by(category.c.position, category.c.id, subcategory.c.position, subcategory.c.id)
        ).all()
        names: dict[int, str] = {}
        children: dict[int, list[SubcategoryNode]] = {}
        for category_id, category_name, subcategory_id, subcategory_name in rows:
            names[category_id] = category_name
            children.setdefault(category_id, [])
            if subcategory_id is not None:
                children[category_id].append(SubcategoryNode(subcategory_id, subcategory_name))
        return [CategoryNode(i, names[i], tuple(children[i])) for i in names]

    def subcategory_names(self, household_name: str = DEFAULT_HOUSEHOLD) -> dict[int, str]:
        """Subcategory names by id, for where a person reads them (D-052)."""
        return {
            node.subcategory_id: node.name
            for category_node in self.tree(household_name)
            for node in category_node.subcategories
        }

    def subcategory_id(self, name: str, household_name: str = DEFAULT_HOUSEHOLD) -> int:
        """The id of a subcategory a person typed (D-052)."""
        found: int | None = self.conn.execute(
            select(subcategory.c.id).where(
                subcategory.c.household_id == self.household_id(household_name),
                subcategory.c.name == name,
            )
        ).scalar_one_or_none()
        if found is None:
            raise SubcategoryNotFound(f"no subcategory named {name!r}")
        return found

    def household_id(self, name: str, *, create: bool = False) -> int:
        """The id of the household called `name`; created when `create`, else
        HouseholdNotFound."""
        found: int | None = self.conn.execute(
            select(household.c.id).where(household.c.name == name)
        ).scalar_one_or_none()
        if found is not None:
            return found
        if not create:
            raise HouseholdNotFound(f"no household named {name!r}")
        created: int = self.conn.execute(
            insert(household).values(name=name).returning(household.c.id)
        ).scalar_one()
        return created
