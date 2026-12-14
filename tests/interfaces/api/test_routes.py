"""Each route's JSON matches its service's fields, so the generated frontend types hold."""

from dataclasses import fields
from datetime import date
from typing import get_args

import pytest

from our_pocket.db.schema import BATCH_STATUSES
from our_pocket.etl.load import BatchStore
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.interfaces.api.responses import BatchStatus
from our_pocket.services import (
    AccountFreshness,
    AccountNetWorth,
    AccountService,
    BatchSummary,
    PositionAtCost,
)
from our_pocket.synthetic.trade_republic import SyntheticExport

pytestmark = pytest.mark.db


def _import(conn, account, synthetic, name: str = "export.csv") -> int:
    return ImportPipeline(conn).run(synthetic.to_csv_bytes(), name, account)


def test_freshness_shape(client, conn, tr_account, synthetic):
    BatchStore(conn).commit(_import(conn, tr_account, synthetic))

    response = client.get("/api/accounts/freshness")

    assert response.status_code == 200
    [freshness] = response.json()
    assert set(freshness) == {f.name for f in fields(AccountFreshness)}
    assert (freshness["account_id"], freshness["account"]) == (tr_account.id, "TR Depot")
    assert freshness["days_since_commit"] == 0
    assert freshness["is_stale"] is False
    assert len(freshness["data_through"]) == len("2026-12-08")  # ISO date


def test_batches_shape_and_filter(client, conn, tr_account, synthetic):
    rejected = _import(conn, tr_account, synthetic)
    BatchStore(conn).reject(rejected, "wrong account")
    staged = _import(conn, tr_account, synthetic, "again.csv")

    every = client.get("/api/batches").json()
    assert [b["batch_id"] for b in every] == [staged, rejected]
    assert set(every[0]) == {f.name for f in fields(BatchSummary)} | {"new_count"}
    assert every[0]["new_count"] == len(synthetic.rows)
    assert [b["batch_id"] for b in client.get("/api/batches?status=staged").json()] == [staged]


def test_unknown_status_is_422(client):
    assert client.get("/api/batches?status=done").status_code == 422


def test_batch_statuses_match_the_database():
    assert get_args(BatchStatus) == BATCH_STATUSES


def test_month_ends_shape(client, conn, tr_account, synthetic):
    BatchStore(conn).commit(_import(conn, tr_account, synthetic), accept_warnings=True)

    month_ends = client.get("/api/ledger/month-ends").json()

    assert set(month_ends[0]) == {"month", "cash", "positions_by_asset_class", "total"}
    assert month_ends[0]["month"] == synthetic.rows[0]["date"][:7]
    assert month_ends[-1]["month"] == date.today().isoformat()[:7]
    last = month_ends[-1]
    assert last["total"] == pytest.approx(
        last["cash"] + sum(last["positions_by_asset_class"].values())
    )
    assert client.get(f"/api/ledger/month-ends?account_id={tr_account.id}").json() == month_ends


def test_positions_shape(client, conn, tr_account, synthetic):
    BatchStore(conn).commit(_import(conn, tr_account, synthetic), accept_warnings=True)

    positions = client.get(f"/api/ledger/positions?account_id={tr_account.id}").json()

    assert set(positions[0]) == {f.name for f in fields(PositionAtCost)}
    assert {p["isin"] for p in positions} == {
        isin for isin, quantity in synthetic.positions.items() if quantity > 0
    }


def test_net_worth_by_account_shape(client, conn, tr_account, synthetic):
    BatchStore(conn).commit(_import(conn, tr_account, synthetic), accept_warnings=True)

    [tr_depot] = client.get("/api/accounts/net-worth").json()

    assert set(tr_depot) == {f.name for f in fields(AccountNetWorth)} | {"total"}
    assert (tr_depot["account_id"], tr_depot["account"]) == (tr_account.id, "TR Depot")
    assert tr_depot["cash"] == pytest.approx(float(synthetic.cash))


@pytest.mark.parametrize("route", ["/api/ledger/month-ends", "/api/ledger/positions"])
def test_unknown_account_is_404(client, route):
    response = client.get(f"{route}?account_id=999999")
    assert response.status_code == 404
    assert "999999" in response.json()["detail"]


@pytest.mark.parametrize("route", ["/api/ledger/month-ends", "/api/ledger/positions"])
def test_an_account_name_is_not_an_id(client, route):
    """Names are for people; a client sending one gets 422, not the household's numbers."""
    assert client.get(f"{route}?account_id=TR Depot").status_code == 422


@pytest.mark.parametrize(
    "route", ["/api/ledger/month-ends", "/api/ledger/positions", "/api/accounts/net-worth"]
)
def test_missing_buys_is_409_with_the_reason(client, conn, tr_account, synthetic, route):
    sold = next(r["symbol"] for r in synthetic.rows if r["type"] == "SELL")
    rows = [r for r in synthetic.rows if not (r["type"] == "BUY" and r["symbol"] == sold)]
    content = SyntheticExport(rows=rows, positions={}).to_csv_bytes()
    batch_id = ImportPipeline(conn).run(content, "x.csv", tr_account)
    BatchStore(conn).commit(batch_id, accept_warnings=True)

    response = client.get(route)

    assert response.status_code == 409
    assert sold in response.json()["detail"]


def test_a_healthy_account_loads_while_another_misses_buys(client, conn, tr_account, synthetic):
    """The screen falls back to one account when the household can't be valued."""
    sold = next(r["symbol"] for r in synthetic.rows if r["type"] == "SELL")
    rows = [r for r in synthetic.rows if not (r["type"] == "BUY" and r["symbol"] == sold)]
    broken = AccountService(conn).add("TR Broken", "trade_republic", owner="Alex")
    for account, content in [
        (broken, SyntheticExport(rows=rows, positions={}).to_csv_bytes()),
        (tr_account, synthetic.to_csv_bytes()),
    ]:
        batch_id = ImportPipeline(conn).run(content, f"{account.name}.csv", account)
        BatchStore(conn).commit(batch_id, accept_warnings=True)

    assert client.get("/api/ledger/month-ends").status_code == 409
    freshness = client.get("/api/accounts/freshness").json()  # the screen's account pills
    assert {f["account"] for f in freshness} == {"TR Broken", "TR Depot"}
    healthy = next(f["account_id"] for f in freshness if f["account"] == "TR Depot")
    assert client.get(f"/api/ledger/month-ends?account_id={healthy}").status_code == 200
    assert client.get(f"/api/ledger/positions?account_id={healthy}").status_code == 200
