"""Editing categories over HTTP: JSON matching the services' fields (the generated frontend
types depend on it), and each refusal as the status the Categories screen shows."""

from dataclasses import fields

import pytest

from our_pocket.services.categories import CategoryNode, CategoryService, SubcategoryNode

pytestmark = pytest.mark.db


@pytest.fixture
def seeded(client):
    assert client.get("/api/categories").json() == []
    assert client.post("/api/categories/starter-list").status_code == 204


def _find(client, name: str) -> dict:
    [found] = [
        sub
        for node in client.get("/api/categories").json()
        for sub in node["subcategories"]
        if sub["name"] == name
    ]
    return found


def test_tree_carries_what_the_screen_shows(client, seeded):
    [housing, *_] = client.get("/api/categories").json()
    assert set(housing) == {f.name for f in fields(CategoryNode)}
    assert set(housing["subcategories"][0]) == {f.name for f in fields(SubcategoryNode)}
    assert _find(client, "Buy")["entry_types"] == ["buy"]


def test_add_rename_move_and_merge(client, conn, seeded):
    created = client.post("/api/categories", json={"name": "Kids", "in_spending": True})
    assert created.status_code == 201
    kids = created.json()["id"]
    toys = client.post(f"/api/categories/{kids}/subcategories", json={"name": "Toys"}).json()["id"]
    assert (
        client.patch(f"/api/subcategories/{toys}", json={"name": "Toys & games"}).status_code == 204
    )
    hobbies = _find(client, "Hobbies")["subcategory_id"]
    assert (
        client.post(f"/api/subcategories/{hobbies}/move", json={"category_id": kids}).status_code
        == 204
    )
    assert client.delete(f"/api/subcategories/{toys}?move_to={hobbies}").status_code == 204
    [kids_node] = [n for n in client.get("/api/categories").json() if n["name"] == "Kids"]
    assert [s["name"] for s in kids_node["subcategories"]] == ["Hobbies"]
    assert client.patch(f"/api/categories/{kids}", json={"name": "Children"}).status_code == 204
    assert "Children" in [node.name for node in CategoryService(conn).tree()]


def test_refusals_are_named(client, seeded):
    food = client.get("/api/categories").json()[1]
    assert food["name"] == "Food"
    taken = client.post(
        f"/api/categories/{food['category_id']}/subcategories", json={"name": "Rent"}
    )
    assert (taken.status_code, taken.json()["detail"]) == (
        409,
        "'Rent' is already a subcategory, in Housing",
    )
    for blank in ("  ", "\x1c"):
        renamed = client.patch(f"/api/categories/{food['category_id']}", json={"name": blank})
        assert renamed.status_code == 422
    buy = _find(client, "Buy")["subcategory_id"]
    assert client.delete(f"/api/subcategories/{buy}").status_code == 422
    assert client.delete(f"/api/categories/{food['category_id']}").status_code == 422
    assert client.delete("/api/subcategories/999999").status_code == 404
