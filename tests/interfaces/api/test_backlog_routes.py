"""The backlog over HTTP: JSON matching the services' fields (the generated frontend types
depend on it), confirmations stored, refusals as 422."""

from dataclasses import fields

import pytest

from our_pocket.etl.load import BatchStore
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.services import AccountService
from our_pocket.services.categories import CategoryService
from our_pocket.services.categorisation import (
    BacklogEntry,
    BacklogMonth,
    ConfirmationService,
    CounterpartyGroup,
)
from our_pocket.synthetic import n26 as synth_n26

pytestmark = pytest.mark.db


@pytest.fixture
def committed(conn, synthetic_n26):
    CategoryService(conn).add_starter_list()
    main = AccountService(conn).add(
        "N26 Main", "n26", owner="Alex", export_account_name=synth_n26.MAIN
    )
    batch_id = ImportPipeline(conn).run(synthetic_n26.to_csv_bytes(synth_n26.MAIN), "m.csv", main)
    BatchStore(conn).commit(batch_id, accept_warnings=True)


def test_months_month_and_confirm(client, conn, committed):
    months = client.get("/api/backlog/months").json()
    assert set(months[0]) == {f.name for f in fields(BacklogMonth)}

    month = client.get(f"/api/backlog/months/{months[0]['month']}").json()
    group = month["groups"][0]
    assert set(group) == {f.name for f in fields(CounterpartyGroup)}
    assert set(group["entries"][0]) == {f.name for f in fields(BacklogEntry)}

    groceries = CategoryService(conn).subcategory_id("Groceries")
    picks = [{"entry_id": e["entry_id"], "subcategory_id": groceries} for e in group["entries"]]
    confirmed = client.post("/api/backlog/confirm", json={"picks": picks})
    assert confirmed.json() == {"confirmed": len(picks)}
    assert len(ConfirmationService(conn).confirmed()) == len(picks)


def test_a_bad_month_or_pick_is_422(client, conn, committed):
    assert client.get("/api/backlog/months/April").status_code == 422
    refused = client.post(
        "/api/backlog/confirm", json={"picks": [{"entry_id": 999_999, "subcategory_id": 1}]}
    )
    assert refused.status_code == 422
    assert "no such entry" in refused.json()["detail"]


def test_marking_mixed_shows_on_the_group(client, committed):
    month = client.get("/api/backlog/months").json()[0]["month"]
    name = client.get(f"/api/backlog/months/{month}").json()["groups"][0]["name"]

    marked = client.put(
        "/api/counterparties/mixed", json={"counterparty_name": name, "mixed": True}
    )

    assert marked.status_code == 204
    groups = client.get(f"/api/backlog/months/{month}").json()["groups"]
    assert next(g for g in groups if g["name"] == name)["mixed"]
    empty = {"counterparty_name": " ", "mixed": True}
    assert client.put("/api/counterparties/mixed", json=empty).status_code == 422
