"""Upload and Review over HTTP (U10, U11): the JSON matches the services' fields, so the
generated frontend types hold, and each refusal has the status the screen tells apart."""

from dataclasses import fields

import pytest

from our_pocket.services import AccountService
from our_pocket.services.batches import BatchReview, CommitOutcome, ReviewRow
from our_pocket.services.categories import CategoryService
from our_pocket.synthetic import n26 as synth_n26

pytestmark = pytest.mark.db


def _upload(client, account_id: int, content: bytes, name: str = "export.csv"):
    return client.post(
        "/api/batches", data={"account_id": account_id}, files={"file": (name, content, "text/csv")}
    )


@pytest.fixture
def main(conn):
    CategoryService(conn).add_starter_list()
    return AccountService(conn).add(
        "N26 Main", "n26", owner="Alex", export_account_name=synth_n26.MAIN
    )


def test_upload_review_and_commit_with_a_pick(client, conn, main, synthetic_n26):
    uploaded = _upload(client, main.id, synthetic_n26.to_csv_bytes(synth_n26.MAIN))
    assert uploaded.status_code == 201
    batch_id = uploaded.json()["batch_id"]
    assert uploaded.json()["status"] == "staged"

    review = client.get(f"/api/batches/{batch_id}/review").json()
    assert set(review) == {f.name for f in fields(BatchReview)}
    assert set(review["rows"][0]) == {f.name for f in fields(ReviewRow)}
    assert len(review["rows"]) == len(synthetic_n26.space_rows(synth_n26.MAIN))

    row = next(r for r in review["rows"] if r["confirmable"])
    groceries = CategoryService(conn).subcategory_id("Groceries")
    committed = client.post(
        f"/api/batches/{batch_id}/commit",
        json={"picks": [{"staged_row_id": row["staged_row_id"], "subcategory_id": groceries}]},
    )
    assert committed.status_code == 200
    assert set(committed.json()) == {f.name for f in fields(CommitOutcome)}
    assert committed.json()["confirmed"] == 1


def test_a_refused_upload_says_why(client, main, synthetic):
    response = _upload(client, main.id, synthetic.to_csv_bytes(), "tr.csv")
    assert response.status_code == 201
    assert response.json()["status"] == "rejected"
    assert "trade_republic" in response.json()["refusal"]


def test_the_same_upload_twice_is_409(client, main, synthetic_n26):
    content = synthetic_n26.to_csv_bytes(synth_n26.MAIN)
    _upload(client, main.id, content)
    response = _upload(client, main.id, content)
    assert response.status_code == 409
    assert "already batch" in response.json()["detail"]


def test_unknown_account_and_batch_are_404(client, synthetic_n26):
    assert _upload(client, 999_999, synthetic_n26.to_csv_bytes(synth_n26.MAIN)).status_code == 404
    assert client.get("/api/batches/999999/review").status_code == 404
    assert client.post("/api/batches/999999/commit", json={}).status_code == 404


def test_an_unaccepted_warning_is_409_and_a_bad_pick_422(client, main, synthetic_n26):
    # Rows of a deleted space: warnings.
    batch_id = _upload(client, main.id, synthetic_n26.mixed_csv_bytes()).json()["batch_id"]

    blocked = client.post(f"/api/batches/{batch_id}/commit", json={"accept_warnings": False})
    assert blocked.status_code == 409
    assert "warning" in blocked.json()["detail"]

    bad_pick = client.post(
        f"/api/batches/{batch_id}/commit",
        json={"accept_warnings": True, "picks": [{"staged_row_id": 1, "subcategory_id": 1}]},
    )
    assert bad_pick.status_code == 422

    assert client.get(f"/api/batches/{batch_id}/review").json()["status"] == "staged"


def test_reject_needs_a_reason_and_a_staged_batch(client, main, synthetic_n26):
    batch_id = _upload(client, main.id, synthetic_n26.to_csv_bytes(synth_n26.MAIN)).json()[
        "batch_id"
    ]
    assert client.post(f"/api/batches/{batch_id}/reject", json={"reason": " "}).status_code == 422
    assert (
        client.post(f"/api/batches/{batch_id}/reject", json={"reason": "wrong file"}).status_code
        == 204
    )
    again = client.post(f"/api/batches/{batch_id}/reject", json={"reason": "wrong file"})
    assert again.status_code == 409


def test_categories_in_display_order(client, main):
    tree = client.get("/api/categories").json()
    assert [c["name"] for c in tree[:2]] == ["Housing", "Food"]
    assert tree[1]["subcategories"][0]["name"] == "Groceries"


def test_no_categories_before_the_starter_list(client):
    assert client.get("/api/categories").json() == []
