"""Tests for the ETL pipeline that ingests shipments in bulk."""

import json

import pytest
from fastapi.testclient import TestClient

from src.app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "test.db"))
    with TestClient(app) as c:
        yield c


SAMPLE_RECORD = {
    "customer_name": "Alice Smith",
    "customer_email": "alice@example.com",
    "address_line1": "123 Main St",
    "city": "Ottawa",
    "region": "Ontario",
    "postal_code": "K1A 0B1",
    "country": "Canada",
    "contents": "Electronics",
    "weight_kg": 2.5,
    "estimated_delivery_at": "2027-01-15T12:00:00",
}


def test_etl_ingest_single_json(client):
    payload = {"data": json.dumps(SAMPLE_RECORD), "format": "json"}
    resp = client.post("/etl/ingest", json=payload)
    assert resp.status_code == 200
    result = resp.json()
    assert result["total_records"] == 1
    assert result["loaded"] == 1
    assert result["errors"] == 0


def test_etl_ingest_multiple_json(client):
    records = [SAMPLE_RECORD, {**SAMPLE_RECORD, "customer_email": "bob@example.com"}]
    payload = {"data": json.dumps(records), "format": "json"}
    resp = client.post("/etl/ingest", json=payload)
    result = resp.json()
    assert result["total_records"] == 2
    assert result["loaded"] == 2


def test_etl_ingest_csv(client):
    csv_data = (
        "customer_name,customer_email,address_line1,city,region,postal_code,country,contents,weight_kg,estimated_delivery_at\n"
        "Alice Smith,alice@example.com,123 Main St,Ottawa,Ontario,K1A 0B1,Canada,Electronics,2.5,2027-01-15T12:00:00\n"
    )
    payload = {"data": csv_data, "format": "csv"}
    resp = client.post("/etl/ingest", json=payload)
    result = resp.json()
    assert result["total_records"] == 1
    assert result["loaded"] == 1


def test_etl_ingest_bad_record(client):
    bad = {"customer_name": ""}  # missing required fields
    payload = {"data": json.dumps(bad), "format": "json"}
    resp = client.post("/etl/ingest", json=payload)
    result = resp.json()
    assert result["errors"] == 1
    assert result["loaded"] == 0
    assert len(result["error_details"]) == 1


def test_etl_ingest_mixed_good_and_bad(client):
    records = [SAMPLE_RECORD, {"customer_name": ""}]
    payload = {"data": json.dumps(records), "format": "json"}
    resp = client.post("/etl/ingest", json=payload)
    result = resp.json()
    assert result["total_records"] == 2
    assert result["loaded"] == 1
    assert result["errors"] == 1


def test_etl_shipments_appear_in_list(client):
    payload = {"data": json.dumps(SAMPLE_RECORD), "format": "json"}
    client.post("/etl/ingest", json=payload)
    resp = client.get("/shipments")
    shipments = resp.json()
    assert len(shipments) == 1
    assert shipments[0]["customer_name"] == "Alice Smith"


def test_etl_ingest_no_estimated_delivery(client):
    record = {k: v for k, v in SAMPLE_RECORD.items() if k != "estimated_delivery_at"}
    payload = {"data": json.dumps(record), "format": "json"}
    resp = client.post("/etl/ingest", json=payload)
    result = resp.json()
    assert result["loaded"] == 1


def test_etl_ingest_invalid_json(client):
    payload = {"data": "not json at all", "format": "json"}
    resp = client.post("/etl/ingest", json=payload)
    assert resp.status_code == 422
