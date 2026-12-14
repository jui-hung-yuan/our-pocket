from sqlalchemy import Connection, Table, insert, select

from our_pocket.db.schema import DEFAULT_HOUSEHOLD, account, household, person
from our_pocket.etl.models import Account, Institution
from our_pocket.etl.registry import default_registry

_ACCOUNT_COLUMNS = select(
    account.c.id,
    account.c.name,
    account.c.institution,
    account.c.household_id,
    account.c.export_account_name,
)


class AccountNotFound(LookupError):
    pass


def _to_account(
    account_id: int,
    name: str,
    institution: str,
    household_id: int,
    export_account_name: str | None,
) -> Account:
    return Account(account_id, name, Institution(institution), household_id, export_account_name)


class AccountService:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    @staticmethod
    def supported_institutions() -> tuple[Institution, ...]:
        return tuple(sorted({t.institution for t in default_registry()}))

    def add(
        self,
        name: str,
        institution: Institution,
        *,
        owner: str | None = None,
        household_name: str = DEFAULT_HOUSEHOLD,
        export_account_name: str | None = None,
    ) -> Account:
        """Create an account; `owner=None` makes it a joint household account."""
        if institution not in self.supported_institutions():
            raise ValueError(
                f"unsupported institution {institution!r}; "
                f"known: {', '.join(self.supported_institutions())}"
            )
        if owner is not None:
            owner = owner.strip()
            if not owner:
                # An empty name must not fall through to a joint account (D-024).
                raise ValueError("owner is empty; name the person, or use --joint")
        export_account_name = self._check_export_name(institution, export_account_name)
        household_id = self._get_or_create(household, name=household_name)
        owner_id = (
            None
            if owner is None
            else self._get_or_create(person, household_id=household_id, name=owner)
        )
        account_id = self.conn.execute(
            insert(account)
            .values(
                household_id=household_id,
                owner_person_id=owner_id,
                institution=institution,
                name=name,
                export_account_name=export_account_name,
            )
            .returning(account.c.id)
        ).scalar_one()
        return Account(
            account_id, name, Institution(institution), household_id, export_account_name
        )

    def list_accounts(self) -> list[Account]:
        return [
            _to_account(*row)
            for row in self.conn.execute(_ACCOUNT_COLUMNS.order_by(account.c.name))
        ]

    def get(self, name: str) -> Account:
        """The account a person names (CLI, snapshot files); code passes ids (get_by_id)."""
        row = self.conn.execute(_ACCOUNT_COLUMNS.where(account.c.name == name)).one_or_none()
        if row is None:
            raise AccountNotFound(f"no account named {name!r}")
        return _to_account(*row)

    def get_by_id(self, account_id: int) -> Account:
        row = self.conn.execute(_ACCOUNT_COLUMNS.where(account.c.id == account_id)).one_or_none()
        if row is None:
            raise AccountNotFound(f"no account with id {account_id}")
        return _to_account(*row)

    @staticmethod
    def _check_export_name(institution: Institution, export_account_name: str | None) -> str | None:
        """Formats whose rows name their account (N26) need that name, so imports can check
        it; others can't use one."""
        named = {t.institution for t in default_registry() if t.account_column is not None}
        name = (export_account_name or "").strip()
        if institution in named and not name:
            raise ValueError(
                f"{institution} accounts need --export-name, the space name as in the export"
            )
        if institution not in named and export_account_name is not None:
            raise ValueError(f"{institution} exports name no account; drop --export-name")
        return name or None

    def _get_or_create(self, table: Table, **values: object) -> int:
        existing: int | None = self.conn.execute(
            select(table.c.id).where(*(table.c[k] == v for k, v in values.items()))
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        created: int = self.conn.execute(
            insert(table).values(**values).returning(table.c.id)
        ).scalar_one()
        return created
