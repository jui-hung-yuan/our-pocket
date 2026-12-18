"""Categories and their subcategories (D-041): the list an entry is confirmed against, and the
edits members make to it (D-058)."""

from dataclasses import dataclass

from sqlalchemy import Connection, Table, delete, func, insert, select, update

from our_pocket.db.schema import (
    DEFAULT_HOUSEHOLD,
    category,
    category_rule,
    confirmation,
    household,
    subcategory,
    type_subcategory,
)
from our_pocket.services.categories.starter_list import (
    NOT_IN_SPENDING,
    STARTER_LIST,
    TYPE_SUBCATEGORIES,
)


@dataclass(frozen=True)
class SubcategoryNode:
    """A subcategory as a screen lists it: the id to send back, the name to show, and what a
    merge or removal would carry: its confirmed entries, accepted rules and the entry types
    set to it."""

    subcategory_id: int
    name: str
    entries: int = 0
    rules: int = 0
    entry_types: tuple[str, ...] = ()


@dataclass(frozen=True)
class CategoryNode:
    """A category with its subcategories, both in display order."""

    category_id: int
    name: str
    in_spending: bool
    subcategories: tuple[SubcategoryNode, ...]


class SubcategoryNotFound(LookupError):
    """No subcategory by that name or id in the household."""


class CategoryNotFound(LookupError):
    """No category by that id in the household."""


class HouseholdNotFound(LookupError):
    """No household by that name."""


class NameTaken(ValueError):
    """A category or subcategory name the household already uses."""


class EditRefused(ValueError):
    """An edit that would lose something, a category's subcategories or the subcategory an
    entry type is set to, or a name with nothing in it."""


class CategoryService:
    """The household's categories and subcategories: the tree, typed names turned into ids,
    and the edits members make (D-058)."""

    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def add_starter_list(self, household_name: str = DEFAULT_HOUSEHOLD) -> int:
        """Add the starter list's categories and subcategories that don't exist yet, by name,
        and set each entry type in TYPE_SUBCATEGORIES that has no subcategory yet; returns how
        many categories and subcategories were added. The household is created if it doesn't
        exist. A starter subcategory a member renamed is added again under its old name."""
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
                        in_spending=category_name not in NOT_IN_SPENDING,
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
        self._set_entry_types(household_id)
        return added

    def _set_entry_types(self, household_id: int) -> None:
        """Each entry type in TYPE_SUBCATEGORIES not set yet, set to its starter subcategory
        when one of that name exists."""
        set_already = set(
            self.conn.execute(
                select(type_subcategory.c.entry_type).where(
                    type_subcategory.c.household_id == household_id
                )
            ).scalars()
        )
        ids = dict(
            self.conn.execute(
                select(subcategory.c.name, subcategory.c.id).where(
                    subcategory.c.household_id == household_id,
                    subcategory.c.name.in_(set(TYPE_SUBCATEGORIES.values())),
                )
            ).all()
        )
        for entry_type, name in TYPE_SUBCATEGORIES.items():
            if entry_type not in set_already and name in ids:
                self.conn.execute(
                    insert(type_subcategory).values(
                        household_id=household_id, entry_type=entry_type, subcategory_id=ids[name]
                    )
                )

    def tree(self, household_name: str = DEFAULT_HOUSEHOLD) -> list[CategoryNode]:
        """Every category with its subcategories, in display order, each subcategory with its
        confirmed entries, accepted rules and entry types."""
        household_id = self.household_id(household_name)
        rows = self.conn.execute(
            select(
                category.c.id,
                category.c.name,
                category.c.in_spending,
                subcategory.c.id,
                subcategory.c.name,
            )
            .select_from(
                category.outerjoin(subcategory, subcategory.c.category_id == category.c.id)
            )
            .where(category.c.household_id == household_id)
            .order_by(category.c.position, category.c.id, subcategory.c.position, subcategory.c.id)
        ).all()
        entries = self._count_by_subcategory(confirmation, household_id)
        rules = self._count_by_subcategory(category_rule, household_id)
        entry_types: dict[int, list[str]] = {}
        for entry_type, subcategory_id in self.conn.execute(
            select(type_subcategory.c.entry_type, type_subcategory.c.subcategory_id)
            .where(type_subcategory.c.household_id == household_id)
            .order_by(type_subcategory.c.entry_type)
        ):
            entry_types.setdefault(subcategory_id, []).append(entry_type)
        categories: dict[int, tuple[str, bool]] = {}
        children: dict[int, list[SubcategoryNode]] = {}
        for category_id, category_name, in_spending, subcategory_id, subcategory_name in rows:
            categories[category_id] = (category_name, in_spending)
            children.setdefault(category_id, [])
            if subcategory_id is not None:
                children[category_id].append(
                    SubcategoryNode(
                        subcategory_id,
                        subcategory_name,
                        entries.get(subcategory_id, 0),
                        rules.get(subcategory_id, 0),
                        tuple(entry_types.get(subcategory_id, ())),
                    )
                )
        return [
            CategoryNode(i, name, in_spending, tuple(children[i]))
            for i, (name, in_spending) in categories.items()
        ]

    def _count_by_subcategory(self, table: Table, household_id: int) -> dict[int, int]:
        """Rows of `table` per subcategory of the household: confirmations, or rules (a
        rejected rule has no subcategory, so isn't counted)."""
        return dict(
            self.conn.execute(
                select(table.c.subcategory_id, func.count())
                .join(subcategory, subcategory.c.id == table.c.subcategory_id)
                .where(subcategory.c.household_id == household_id)
                .group_by(table.c.subcategory_id)
            ).all()
        )

    def subcategory_names(self, household_name: str = DEFAULT_HOUSEHOLD) -> dict[int, str]:
        """Subcategory names by id, for where a person reads them (D-052)."""
        return dict(
            self.conn.execute(
                select(subcategory.c.id, subcategory.c.name).where(
                    subcategory.c.household_id == self.household_id(household_name)
                )
            ).all()
        )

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

    # ---------------------------------------------------------------- categories

    def add_category(
        self, name: str, *, in_spending: bool = True, household_name: str = DEFAULT_HOUSEHOLD
    ) -> int:
        """Add an empty category after the others; returns its id. NameTaken when the household
        has a category of that name; EditRefused for a blank name."""
        household_id = self.household_id(household_name)
        clean = self._free_category_name(household_id, name)
        last: int | None = self.conn.execute(
            select(func.max(category.c.position)).where(category.c.household_id == household_id)
        ).scalar_one()
        created: int = self.conn.execute(
            insert(category)
            .values(
                household_id=household_id,
                name=clean,
                position=0 if last is None else last + 1,
                in_spending=in_spending,
            )
            .returning(category.c.id)
        ).scalar_one()
        return created

    def rename_category(
        self, category_id: int, name: str, household_name: str = DEFAULT_HOUSEHOLD
    ) -> None:
        """Rename a category; its subcategories and their entries are left as they are.
        NameTaken when another category has the name."""
        household_id = self.household_id(household_name)
        self._ensure_category(household_id, category_id)
        clean = self._free_category_name(household_id, name, keep=category_id)
        self.conn.execute(update(category).where(category.c.id == category_id).values(name=clean))

    def remove_category(
        self,
        category_id: int,
        *,
        move_to: int | None = None,
        household_name: str = DEFAULT_HOUSEHOLD,
    ) -> None:
        """Remove a category. Its subcategories, with their entries, move to the end of
        category `move_to`; without one, EditRefused unless it has none."""
        household_id = self.household_id(household_name)
        self._ensure_category(household_id, category_id)
        children = self._children(category_id)
        if children:
            if move_to is None:
                raise EditRefused("pick a category for its subcategories")
            if move_to == category_id:
                raise EditRefused("its subcategories can't move into the category removed")
            self._ensure_category(household_id, move_to)
            self._place(move_to, self._children(move_to) + children)
        self.conn.execute(delete(category).where(category.c.id == category_id))

    # ---------------------------------------------------------------- subcategories

    def add_subcategory(
        self, category_id: int, name: str, household_name: str = DEFAULT_HOUSEHOLD
    ) -> int:
        """Add a subcategory at the end of a category; returns its id. NameTaken when any
        subcategory of the household has the name, since a name is found alone (D-052)."""
        household_id = self.household_id(household_name)
        self._ensure_category(household_id, category_id)
        clean = self._free_subcategory_name(household_id, name)
        created: int = self.conn.execute(
            insert(subcategory)
            .values(
                household_id=household_id,
                category_id=category_id,
                name=clean,
                position=len(self._children(category_id)),
            )
            .returning(subcategory.c.id)
        ).scalar_one()
        return created

    def rename_subcategory(
        self, subcategory_id: int, name: str, household_name: str = DEFAULT_HOUSEHOLD
    ) -> None:
        """Rename a subcategory. Confirmations, rules and entry types keep it, being keyed by
        id. NameTaken when another subcategory has the name."""
        household_id = self.household_id(household_name)
        self._category_of(household_id, subcategory_id)
        clean = self._free_subcategory_name(household_id, name, keep=subcategory_id)
        self.conn.execute(
            update(subcategory).where(subcategory.c.id == subcategory_id).values(name=clean)
        )

    def move_subcategory(
        self,
        subcategory_id: int,
        category_id: int,
        *,
        before: int | None = None,
        household_name: str = DEFAULT_HOUSEHOLD,
    ) -> None:
        """Move a subcategory into a category, its own or another, just before subcategory
        `before`, or last when `before` is None or not in that category. Its entries go with
        it, so their category follows (D-041)."""
        household_id = self.household_id(household_name)
        from_category = self._category_of(household_id, subcategory_id)
        self._ensure_category(household_id, category_id)
        rest = [i for i in self._children(category_id) if i != subcategory_id]
        at = rest.index(before) if before in rest else len(rest)
        self._place(category_id, [*rest[:at], subcategory_id, *rest[at:]])
        if from_category != category_id:
            self._place(from_category, self._children(from_category))

    def remove_subcategory(
        self,
        subcategory_id: int,
        *,
        move_to: int | None = None,
        household_name: str = DEFAULT_HOUSEHOLD,
    ) -> None:
        """Remove a subcategory. With `move_to` (a merge) its confirmations, each keeping its
        blind flag, its rules and its entry types move to that subcategory. Without, its
        entries become uncategorised: their confirmations and its rules are deleted (U17). An
        entry type set to it needs a `move_to`, else EditRefused."""
        household_id = self.household_id(household_name)
        from_category = self._category_of(household_id, subcategory_id)
        if move_to is None:
            if self._entry_types(subcategory_id):
                raise EditRefused("entry types are set to it: pick a subcategory for them")
            for table in (confirmation, category_rule):
                self.conn.execute(delete(table).where(table.c.subcategory_id == subcategory_id))
        else:
            if move_to == subcategory_id:
                raise EditRefused("a subcategory can't merge into itself")
            self._category_of(household_id, move_to)
            for table in (confirmation, category_rule, type_subcategory):
                self.conn.execute(
                    update(table)
                    .where(table.c.subcategory_id == subcategory_id)
                    .values(subcategory_id=move_to)
                )
        self.conn.execute(delete(subcategory).where(subcategory.c.id == subcategory_id))
        self._place(from_category, self._children(from_category))

    # ---------------------------------------------------------------- helpers

    def _ensure_category(self, household_id: int, category_id: int) -> None:
        """CategoryNotFound unless the category is the household's: an id from another
        household is treated as unknown."""
        found = self.conn.execute(
            select(category.c.id).where(
                category.c.id == category_id, category.c.household_id == household_id
            )
        ).scalar_one_or_none()
        if found is None:
            raise CategoryNotFound(f"no category {category_id}")

    def _category_of(self, household_id: int, subcategory_id: int) -> int:
        """The category of one of the household's subcategories; SubcategoryNotFound for an
        id that isn't the household's."""
        found: int | None = self.conn.execute(
            select(subcategory.c.category_id).where(
                subcategory.c.id == subcategory_id, subcategory.c.household_id == household_id
            )
        ).scalar_one_or_none()
        if found is None:
            raise SubcategoryNotFound(f"no subcategory {subcategory_id}")
        return found

    def _children(self, category_id: int) -> list[int]:
        return list(
            self.conn.execute(
                select(subcategory.c.id)
                .where(subcategory.c.category_id == category_id)
                .order_by(subcategory.c.position, subcategory.c.id)
            ).scalars()
        )

    def _entry_types(self, subcategory_id: int) -> list[str]:
        return list(
            self.conn.execute(
                select(type_subcategory.c.entry_type).where(
                    type_subcategory.c.subcategory_id == subcategory_id
                )
            ).scalars()
        )

    def _place(self, category_id: int, subcategory_ids: list[int]) -> None:
        """Put these subcategories in this category, in this order."""
        for position, subcategory_id in enumerate(subcategory_ids):
            self.conn.execute(
                update(subcategory)
                .where(subcategory.c.id == subcategory_id)
                .values(category_id=category_id, position=position)
            )

    def _free_category_name(self, household_id: int, name: str, keep: int | None = None) -> str:
        """`name` tidied, if no category but `keep` has it; else NameTaken."""
        clean = _tidy(name)
        taken = self.conn.execute(
            select(category.c.id).where(
                category.c.household_id == household_id, category.c.name == clean
            )
        ).scalar_one_or_none()
        if taken is not None and taken != keep:
            raise NameTaken(f"a category is already called {clean!r}")
        return clean

    def _free_subcategory_name(self, household_id: int, name: str, keep: int | None = None) -> str:
        """`name` tidied, if no subcategory but `keep` has it; else NameTaken, naming where."""
        clean = _tidy(name)
        taken = self.conn.execute(
            select(subcategory.c.id, category.c.name)
            .join(category, category.c.id == subcategory.c.category_id)
            .where(subcategory.c.household_id == household_id, subcategory.c.name == clean)
        ).one_or_none()
        if taken is not None and taken.id != keep:
            raise NameTaken(f"{clean!r} is already a subcategory, in {taken.name}")
        return clean


def _tidy(name: str) -> str:
    """A typed name with its spaces collapsed; EditRefused when nothing is left."""
    tidy = " ".join(name.split())
    if not tidy:
        raise EditRefused("a name can't be empty")
    return tidy
