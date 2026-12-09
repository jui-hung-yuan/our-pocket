"""Each route's JSON matches its service's fields, so the generated frontend types hold."""

from dataclasses import fields
from typing import get_args

import pytest

from our_pocket.db.schema import BATCH_STATUSES
from our_pocket.etl.load import BatchStore
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.interfaces.api.responses import BatchStatus
from our_pocket.services import AccountFreshness, BatchSummary

pytestmark = pytest.mark.db


def _import(conn, account, synthetic, name: str = "export.csv") -> int:
    return ImportPipeline(conn).run(synthetic.to_csv_bytes(), name, account)


def test_freshness_shape(client, conn, tr_account, synthetic):
    BatchStore(conn).commit(_import(conn, tr_account, synthetic))

    response = client.get("/api/accounts/freshness")

    assert response.status_code == 200
    [freshness] = response.json()
    assert set(freshness) == {f.name for f in fields(AccountFreshness)}
    assert freshness["account"] == "TR Depot"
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
