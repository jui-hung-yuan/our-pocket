"""Read-only queries over committed ledger entries (L3).

This is the surface future agent tools will wrap: it only reads ledger_entry, never
the staging tables, so an agent can't see unreviewed data.
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import ColumnElement, Connection, Row, Select, func, select

from our_pocket.db.schema import account, ledger_entry
from our_pocket.etl.models import Institution
from our_pocket.services.cost_basis import CostBasis


@dataclass(frozen=True)
class CashBalance:
    """Summed cash effect, and the entries left out because their cash meaning is unverified
    (cash_effect NULL): their count and summed `amount`, in case it does turn out to be cash."""

    known: Decimal
    unverified_entries: int
    unverified_amount: Decimal


@dataclass(frozen=True)
class HistoryPoint:
    """The end of one day with entries: cash from cash effects (unverified types left out,
    as in CashBalance.known) and the positions held, at cost (D-031), per asset class as the
    export names it ("" for none, D-036). A class with nothing held is absent."""

    day: date
    cash: Decimal
    positions_by_asset_class: Mapping[str, Decimal]

    @property
    def positions_at_cost(self) -> Decimal:
        return sum(self.positions_by_asset_class.values(), Decimal(0))

    @property
    def total(self) -> Decimal:
        return self.cash + self.positions_at_cost


@dataclass(frozen=True)
class PositionAtCost:
    """Shares of one ISIN still held in the accounts asked for, and what they cost (D-031)."""

    isin: str
    instrument_name: str | None
    asset_class: str
    quantity: Decimal
    cost: Decimal


@dataclass(frozen=True)
class AccountNetWorth:
    """One account's cash and positions at cost after its latest entry."""

    account_id: int
    account: str
    institution: Institution
    cash: Decimal
    positions_at_cost: Decimal

    @property
    def total(self) -> Decimal:
        return self.cash + self.positions_at_cost


class LedgerService:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    def positions(
        self, account_id: int | None = None, as_of: date | None = None
    ) -> dict[str, Decimal]:
        """Net quantity per ISIN from buys and sells (non-zero positions only), counting
        entries booked on or before `as_of`."""
        qty = func.sum(ledger_entry.c.quantity)
        stmt = (
            select(ledger_entry.c.isin, qty)
            .where(ledger_entry.c.entry_type.in_(("buy", "sell")), *self._until(as_of))
            .group_by(ledger_entry.c.isin)
            .having(qty != 0)
            .order_by(ledger_entry.c.isin)
        )
        return dict(self.conn.execute(self._for_account(stmt, account_id)).all())

    def cash_balance(self, account_id: int | None = None, as_of: date | None = None) -> CashBalance:
        """Cash at the end of `as_of` (or of everything committed), from cash effects."""
        unverified = ledger_entry.c.cash_effect.is_(None)
        stmt = select(
            func.coalesce(func.sum(ledger_entry.c.cash_effect), 0),
            func.count().filter(unverified),
            func.coalesce(func.sum(ledger_entry.c.amount).filter(unverified), 0),
        ).where(*self._until(as_of))
        known, entries, amount = self.conn.execute(self._for_account(stmt, account_id)).one()
        return CashBalance(Decimal(known), entries, Decimal(amount))

    def totals_by_type(
        self, account_id: int | None = None
    ) -> dict[str, tuple[int, Decimal | None]]:
        """Entry count and summed cash effect per entry type."""
        stmt = (
            select(ledger_entry.c.entry_type, func.count(), func.sum(ledger_entry.c.cash_effect))
            .group_by(ledger_entry.c.entry_type)
            .order_by(ledger_entry.c.entry_type)
        )
        return {
            t: (n, cash) for t, n, cash in self.conn.execute(self._for_account(stmt, account_id))
        }

    def taxes(self, account_id: int | None = None) -> dict[str, tuple[int, Decimal]]:
        """Entry count and summed `tax` per entry type, for entries with non-zero tax.

        Negative is tax withheld, positive is tax refunded (e.g. loss offsetting).
        """
        stmt = (
            select(ledger_entry.c.entry_type, func.count(), func.sum(ledger_entry.c.tax))
            .where(ledger_entry.c.tax != 0)
            .group_by(ledger_entry.c.entry_type)
            .order_by(ledger_entry.c.entry_type)
        )
        return {t: (n, tax) for t, n, tax in self.conn.execute(self._for_account(stmt, account_id))}

    def history(
        self, account_id: int | None = None, institution: Institution | None = None
    ) -> list[HistoryPoint]:
        """Cash and positions at cost at the end of every day with entries, oldest first,
        for one account, one institution's accounts, or all of them. Raises MissingBuys if
        a sale is larger than the position before it in its asset class."""
        le = ledger_entry.c
        stmt = select(
            le.booking_date,
            le.account_id,
            le.entry_type,
            le.isin,
            le.asset_class,
            le.quantity,
            le.cash_effect,
        ).order_by(le.booking_date, le.booked_at.nulls_first(), le.id)
        points: list[HistoryPoint] = []
        cash = Decimal(0)
        costs: defaultdict[str, CostBasis] = defaultdict(CostBasis)
        for entry in self.conn.execute(self._for_account(stmt, account_id, institution)):
            cash += entry.cash_effect or 0
            self._replay_trade(costs, entry)
            by_class = {asset_class: c.total for asset_class, c in costs.items() if c.total}
            point = HistoryPoint(entry.booking_date, cash, by_class)
            if points and points[-1].day == point.day:
                points[-1] = point
            else:
                points.append(point)
        return points

    def month_ends(self, account_id: int | None = None, *, through: date) -> list[HistoryPoint]:
        """Cash and positions at cost at the end of every month from the first entry's through
        `through`'s month, which ends on `through`. A month without entries repeats the one
        before. Raises MissingBuys, as history() does."""
        points = [p for p in self.history(account_id) if p.day <= through]
        month_ends: list[HistoryPoint] = []
        if not points:
            return month_ends
        latest, index = points[0], 0
        month = latest.day.replace(day=1)
        while month <= through:
            following = (month + timedelta(days=31)).replace(day=1)
            end = min(following - timedelta(days=1), through)
            while index < len(points) and points[index].day <= end:
                latest, index = points[index], index + 1
            month_ends.append(HistoryPoint(end, latest.cash, latest.positions_by_asset_class))
            month = following
        return month_ends

    def positions_at_cost(self, account_id: int | None = None) -> list[PositionAtCost]:
        """Shares still held per ISIN, summed over the accounts asked for, each account's at
        average cost as in history(); largest cost first. Raises MissingBuys."""
        le = ledger_entry.c
        stmt = (
            select(
                le.booking_date,
                le.account_id,
                le.entry_type,
                le.isin,
                le.instrument_name,
                le.asset_class,
                le.quantity,
                le.cash_effect,
            )
            .where(le.entry_type.in_(("buy", "sell")))
            .order_by(le.booking_date, le.booked_at.nulls_first(), le.id)
        )
        costs: defaultdict[str, CostBasis] = defaultdict(CostBasis)
        names: dict[str, str] = {}
        for entry in self.conn.execute(self._for_account(stmt, account_id)):
            self._replay_trade(costs, entry)
            if entry.instrument_name:
                names[entry.isin] = entry.instrument_name
        held: defaultdict[tuple[str, str], tuple[Decimal, Decimal]] = defaultdict(
            lambda: (Decimal(0), Decimal(0))
        )
        for asset_class, cost_basis in costs.items():
            for position, (quantity, cost) in cost_basis.holdings().items():
                _, isin = cast(tuple[int, str], position)
                held_quantity, held_cost = held[isin, asset_class]
                held[isin, asset_class] = (held_quantity + quantity, held_cost + cost)
        positions = [
            PositionAtCost(isin, names.get(isin), asset_class, quantity, cost)
            for (isin, asset_class), (quantity, cost) in held.items()
        ]
        return sorted(positions, key=lambda p: (-p.cost, p.isin))

    def net_worth_by_account(self) -> list[AccountNetWorth]:
        """Every account by name, at its latest entry; zero for one without entries.
        Raises MissingBuys."""
        accounts = self.conn.execute(
            select(account.c.id, account.c.name, account.c.institution).order_by(account.c.name)
        )
        by_account = []
        for account_id, name, institution in accounts:
            history = self.history(account_id)
            latest = history[-1] if history else HistoryPoint(date.min, Decimal(0), {})
            by_account.append(
                AccountNetWorth(
                    account_id,
                    name,
                    Institution(institution),
                    latest.cash,
                    latest.positions_at_cost,
                )
            )
        return by_account

    def last_entry_id(self) -> int:
        """Changes whenever entries are committed: a cheap cache key for the history."""
        latest: int | None = self.conn.execute(select(func.max(ledger_entry.c.id))).scalar_one()
        return latest or 0

    @staticmethod
    def _replay_trade(costs: Mapping[str, CostBasis], entry: Row[Any]) -> None:
        """A buy or sale into its asset class's cost basis, keyed by account and ISIN, so a
        sale only meets buys of its own account and class."""
        position = (entry.account_id, entry.isin)
        if entry.entry_type == "buy":
            costs[entry.asset_class or ""].buy(
                position,
                entry.quantity,
                -entry.cash_effect,  # fees included
            )
        elif entry.entry_type == "sell":
            costs[entry.asset_class or ""].sell(position, -entry.quantity, entry.booking_date)

    @staticmethod
    def _until(as_of: date | None) -> list[ColumnElement[bool]]:
        return [] if as_of is None else [ledger_entry.c.booking_date <= as_of]

    @staticmethod
    def _for_account(
        stmt: Select[Any], account_id: int | None, institution: Institution | None = None
    ) -> Select[Any]:
        if account_id is not None:
            stmt = stmt.where(ledger_entry.c.account_id == account_id)
        if institution is None:
            return stmt
        return stmt.join(account, account.c.id == ledger_entry.c.account_id).where(
            account.c.institution == institution
        )
