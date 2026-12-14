"""LedgerService.history: cash and positions at cost at the end of each day."""

import uuid
from datetime import date
from decimal import Decimal

import pytest

from our_pocket.db.schema import account
from our_pocket.etl.load import BatchStore
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.services import AccountService, LedgerService, MissingBuys
from our_pocket.services.cost_basis import CostBasis
from our_pocket.synthetic import n26 as synth_n26
from our_pocket.synthetic.trade_republic import SyntheticExport

pytestmark = pytest.mark.db


def _commit(conn, account, content: bytes, name: str = "export.csv") -> None:
    batch_id = ImportPipeline(conn).run(content, name, account)
    BatchStore(conn).commit(batch_id, accept_warnings=True)


@pytest.fixture
def trade_republic(conn, tr_account, synthetic):
    _commit(conn, tr_account, synthetic.to_csv_bytes())
    return synthetic


def test_cash_on_every_day_is_the_cash_balance_up_to_that_day(conn, trade_republic):
    ledger = LedgerService(conn)
    history = ledger.history()
    assert [p.day for p in history] == sorted(
        {date.fromisoformat(r["date"]) for r in trade_republic.rows}
    )
    for point in history:
        assert point.cash == ledger.cash_balance(as_of=point.day).known, point.day
    assert history[-1].cash == trade_republic.cash


def test_positions_at_cost_follow_the_trades_in_the_export(conn, trade_republic):
    """Replays the export's own rows (not the ledger) through the cost basis: checks the
    history picks the trades, their order and their signs from the ledger correctly."""
    expected = CostBasis()
    by_day: dict[str, Decimal] = {}
    for row in sorted(trade_republic.rows, key=lambda r: (r["date"], r["datetime"])):
        if row["type"] == "BUY":
            paid = -(Decimal(row["amount"]) + Decimal(row["fee"] or 0) + Decimal(row["tax"] or 0))
            expected.buy(row["symbol"], Decimal(row["shares"]), paid)
        elif row["type"] == "SELL":
            expected.sell(row["symbol"], -Decimal(row["shares"]), date.fromisoformat(row["date"]))
        by_day[row["date"]] = expected.total
    history = LedgerService(conn).history()
    assert {p.day.isoformat(): p.positions_at_cost for p in history} == by_day
    assert history[-1].positions_at_cost > 0


def test_household_total_counts_every_space_once(conn, synthetic_n26):
    """P2: space transfers leave the household total unchanged, so the total is the
    sum of the spaces' balances, and of each account's own history."""
    accounts = AccountService(conn)
    account_ids = []
    for i, space in enumerate(synth_n26.SPACES):
        account = accounts.add(f"N26 {i}", "n26", owner="Alex", export_account_name=space)
        _commit(conn, account, synthetic_n26.to_csv_bytes(space), f"{i}.csv")
        account_ids.append(account.id)
    ledger = LedgerService(conn)
    household = ledger.history()[-1]
    assert household.total == sum(synthetic_n26.balances().values())
    assert household.total == sum(ledger.history(i)[-1].total for i in account_ids)
    assert household.positions_at_cost == 0


def test_one_account_only(conn, tr_account, trade_republic, synthetic_n26):
    space = synth_n26.SPACES[0]
    n26 = AccountService(conn).add("N26", "n26", owner="Alex", export_account_name=space)
    _commit(conn, n26, synthetic_n26.to_csv_bytes(space), "n26.csv")
    assert LedgerService(conn).history(tr_account.id)[-1].cash == trade_republic.cash


def test_one_institution_only(conn, tr_account, trade_republic, synthetic_n26):
    accounts = AccountService(conn)
    for i, space in enumerate(synth_n26.SPACES):
        account = accounts.add(f"N26 {i}", "n26", owner="Alex", export_account_name=space)
        _commit(conn, account, synthetic_n26.to_csv_bytes(space), f"{i}.csv")
    ledger = LedgerService(conn)
    assert ledger.history(institution="n26")[-1].total == sum(synthetic_n26.balances().values())
    assert ledger.history(institution="trade_republic") == ledger.history(tr_account.id)
    assert ledger.history(tr_account.id, institution="n26") == []  # both conditions apply


def test_last_entry_id_changes_with_each_commit(conn, tr_account, synthetic):
    ledger = LedgerService(conn)
    assert ledger.last_entry_id() == 0
    _commit(conn, tr_account, SyntheticExport(rows=synthetic.rows[:5], positions={}).to_csv_bytes())
    first = ledger.last_entry_id()
    _commit(conn, tr_account, synthetic.to_csv_bytes(), "full.csv")
    assert 0 < first < ledger.last_entry_id()


def test_a_sale_without_its_buys_is_refused(conn, tr_account, synthetic):
    sold = next(r["symbol"] for r in synthetic.rows if r["type"] == "SELL")
    rows = [r for r in synthetic.rows if not (r["type"] == "BUY" and r["symbol"] == sold)]
    _commit(conn, tr_account, SyntheticExport(rows=rows, positions={}).to_csv_bytes())
    with pytest.raises(MissingBuys, match=f"sold .* of .*{sold}"):
        LedgerService(conn).history()


def test_a_sale_only_uses_buys_in_its_own_account(conn, tr_account, synthetic):
    """The shares were bought in another depot; this one can't sell them."""
    sold = next(r["symbol"] for r in synthetic.rows if r["type"] == "SELL")
    bought_there = [r for r in synthetic.rows if r["type"] == "BUY" and r["symbol"] == sold]
    sold_here = [r for r in synthetic.rows if r not in bought_there]
    other = AccountService(conn).add("TR Other", "trade_republic", owner="Alex")
    _commit(conn, other, SyntheticExport(rows=bought_there, positions={}).to_csv_bytes())
    _commit(conn, tr_account, SyntheticExport(rows=sold_here, positions={}).to_csv_bytes())
    with pytest.raises(MissingBuys):
        LedgerService(conn).history()


def test_empty_ledger_has_no_history(conn):
    assert LedgerService(conn).history() == []


def test_positions_are_split_by_asset_class(conn, trade_republic):
    last = LedgerService(conn).history()[-1]
    assert set(last.positions_by_asset_class) == {"STOCK", "FUND"}
    assert sum(last.positions_by_asset_class.values()) == last.positions_at_cost
    assert last.total == last.cash + last.positions_at_cost


def test_trades_without_an_asset_class_are_unclassified(conn, tr_account, synthetic):
    isin = next(i for i, quantity in synthetic.positions.items() if quantity > 0)  # still held
    rows = [dict(r, asset_class="") if r["symbol"] == isin else r for r in synthetic.rows]
    _commit(conn, tr_account, SyntheticExport(rows=rows, positions={}).to_csv_bytes())
    assert "" in LedgerService(conn).history()[-1].positions_by_asset_class


def test_a_sale_under_another_asset_class_is_refused(conn, tr_account, synthetic):
    """Buys and sales of one ISIN meet in one cost basis only if they share a class."""
    sold = next(r["symbol"] for r in synthetic.rows if r["type"] == "SELL")
    rows = [
        dict(r, asset_class="BOND") if r["type"] == "SELL" and r["symbol"] == sold else r
        for r in synthetic.rows
    ]
    _commit(conn, tr_account, SyntheticExport(rows=rows, positions={}).to_csv_bytes())
    with pytest.raises(MissingBuys):
        LedgerService(conn).history()


# --- month ends, positions at cost, net worth per account -------------------------------


def _row(synthetic, entry_type: str, day: str, **changes: str) -> dict[str, str]:
    """A synthetic row of `entry_type` moved to `day`, with its own transaction id."""
    template = next(r for r in synthetic.rows if r["type"] == entry_type)
    return template | {
        "date": day,
        "datetime": f"{day}T10:00:00.000Z",
        "transaction_id": str(uuid.uuid4()),
        **changes,
    }


def _commit_rows(conn, account, rows) -> None:
    _commit(conn, account, SyntheticExport(rows=rows, positions={}).to_csv_bytes(), "rows.csv")


def _buy(synthetic, day: str, shares: str, amount: str, fee: str = "") -> dict[str, str]:
    price = str(abs(Decimal(amount)) / Decimal(shares))
    return _row(synthetic, "BUY", day, shares=shares, price=price, amount=amount, fee=fee)


def test_month_ends_one_per_month_through_today(conn, tr_account, synthetic):
    deposit = _row(synthetic, "CUSTOMER_INBOUND", "2025-01-15", amount="1000")
    buy = _buy(synthetic, "2025-03-02", shares="2", amount="-150.00")
    _commit_rows(conn, tr_account, [deposit, buy])

    month_ends = LedgerService(conn).month_ends(through=date(2025, 5, 10))

    fund = buy["asset_class"]
    assert [(p.day, p.cash, dict(p.positions_by_asset_class)) for p in month_ends] == [
        (date(2025, 1, 31), Decimal(1000), {}),
        (date(2025, 2, 28), Decimal(1000), {}),  # no entries: January's end again
        (date(2025, 3, 31), Decimal(850), {fund: Decimal(150)}),
        (date(2025, 4, 30), Decimal(850), {fund: Decimal(150)}),
        (date(2025, 5, 10), Decimal(850), {fund: Decimal(150)}),  # today, not May 31
    ]


def test_month_ends_keep_negative_cash(conn, tr_account, synthetic):
    _commit_rows(conn, tr_account, [_buy(synthetic, "2025-03-02", "2", "-150.00")])
    [march] = LedgerService(conn).month_ends(through=date(2025, 3, 20))
    assert march.cash == Decimal(-150)
    assert march.total == 0


def test_month_ends_for_one_account(conn, tr_account, synthetic):
    other = AccountService(conn).add("TR Other", "trade_republic", owner="Alex")
    _commit_rows(conn, tr_account, [_row(synthetic, "CUSTOMER_INBOUND", "2025-01-15", amount="10")])
    _commit_rows(conn, other, [_row(synthetic, "CUSTOMER_INBOUND", "2025-02-15", amount="99")])
    month_ends = LedgerService(conn).month_ends(tr_account.id, through=date(2025, 2, 20))
    assert [(p.day, p.total) for p in month_ends] == [
        (date(2025, 1, 31), Decimal(10)),
        (date(2025, 2, 20), Decimal(10)),
    ]


def test_month_ends_follow_an_account_through_a_rename(conn, tr_account, synthetic):
    _commit_rows(conn, tr_account, [_row(synthetic, "CUSTOMER_INBOUND", "2025-01-15", amount="10")])
    before = LedgerService(conn).month_ends(tr_account.id, through=date(2025, 1, 20))
    conn.execute(account.update().where(account.c.id == tr_account.id).values(name="Renamed"))
    assert LedgerService(conn).month_ends(tr_account.id, through=date(2025, 1, 20)) == before


def test_month_ends_of_an_empty_ledger_are_empty(conn):
    assert LedgerService(conn).month_ends(through=date(2025, 1, 1)) == []


def test_positions_sum_an_isin_across_accounts(conn, tr_account, synthetic):
    other = AccountService(conn).add("TR Other", "trade_republic", owner="Alex")
    _commit_rows(conn, tr_account, [_buy(synthetic, "2025-01-02", "2", "-150.00")])
    _commit_rows(conn, other, [_buy(synthetic, "2025-01-03", "1", "-100.00", fee="-1.00")])

    [position] = LedgerService(conn).positions_at_cost()

    template = next(r for r in synthetic.rows if r["type"] == "BUY")
    assert position.isin == template["symbol"]
    assert position.instrument_name == template["name"]
    assert position.asset_class == template["asset_class"]
    assert (position.quantity, position.cost) == (Decimal(3), Decimal("251.00"))
    assert [p.quantity for p in LedgerService(conn).positions_at_cost(other.id)] == [1]


def test_positions_keep_average_cost_after_partial_sale(conn, tr_account, synthetic):
    buy = _buy(synthetic, "2025-01-02", "20", "-600.00", fee="-1.00")
    sell = _row(
        synthetic, "SELL", "2025-02-02",
        symbol=buy["symbol"], name=buy["name"], asset_class=buy["asset_class"],
        shares="-5", price="40", amount="200.00", fee="-1.00", tax="",
    )  # fmt: skip
    _commit_rows(conn, tr_account, [buy, sell])
    [position] = LedgerService(conn).positions_at_cost()
    assert (position.quantity, position.cost) == (Decimal(15), Decimal("450.75"))


def test_sold_out_position_is_not_listed(conn, tr_account, synthetic):
    buy = _buy(synthetic, "2025-01-02", "5", "-200.00")
    sell = _row(
        synthetic, "SELL", "2025-02-02",
        symbol=buy["symbol"], name=buy["name"], asset_class=buy["asset_class"],
        shares="-5", price="40", amount="200.00", fee="", tax="",
    )  # fmt: skip
    _commit_rows(conn, tr_account, [buy, sell])
    assert LedgerService(conn).positions_at_cost() == []


def test_positions_are_listed_by_cost_largest_first(conn, trade_republic):
    positions = LedgerService(conn).positions_at_cost()
    assert len(positions) > 1
    assert [p.cost for p in positions] == sorted((p.cost for p in positions), reverse=True)
    assert sum(p.cost for p in positions) == LedgerService(conn).history()[-1].positions_at_cost


def test_net_worth_by_account(conn, tr_account, synthetic):
    _commit_rows(
        conn,
        tr_account,
        [
            _row(synthetic, "CUSTOMER_INBOUND", "2025-01-15", amount="1000"),
            _buy(synthetic, "2025-03-02", "2", "-150.00"),
        ],
    )
    n26 = AccountService(conn).add(
        "N26 Main", "n26", owner="Alex", export_account_name="Main Account"
    )

    by_account = LedgerService(conn).net_worth_by_account()

    assert [
        (a.account_id, a.account, a.institution, a.cash, a.positions_at_cost, a.total)
        for a in by_account
    ] == [
        (n26.id, "N26 Main", "n26", Decimal(0), Decimal(0), Decimal(0)),  # no entries yet
        (tr_account.id, "TR Depot", "trade_republic", Decimal(850), Decimal(150), Decimal(1000)),
    ]
