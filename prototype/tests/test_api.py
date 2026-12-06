"""Smoke tests that exercise every layer through the HTTP API."""

import pytest
from fastapi.testclient import TestClient

from src.app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "test.db"))
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_items_start_empty(client):
    response = client.get("/items")
    assert response.status_code == 200
    assert response.json() == []


def test_create_then_list_item(client):
    created = client.post("/items", json={"name": "  Widget ", "description": "A thing"})
    assert created.status_code == 201
    assert created.json() == {"id": 1, "name": "Widget", "description": "A thing"}

    listed = client.get("/items")
    assert listed.json() == [created.json()]


def test_missing_name_is_rejected(client):
    response = client.post("/items", json={"description": "no name"})
    assert response.status_code == 422


def test_blank_name_is_rejected(client):
    response = client.post("/items", json={"name": "   "})
    assert response.status_code == 422


def test_duplicate_name_returns_conflict(client):
    assert client.post("/items", json={"name": "Widget"}).status_code == 201
    assert client.post("/items", json={"name": "Widget"}).status_code == 409
