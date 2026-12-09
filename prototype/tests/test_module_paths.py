"""Part 10 dynamic analysis: error and edge paths of the four modules named in
the Phase 1 acceptance criteria (shipment tracking, driver delegation,
delivery confirmation, alerts) and of the ETL pipeline.

Tests marked xfail document defects found during Part 10 testing. They are
strict, so once a defect is fixed the test passes, pytest reports XPASS as a
failure, and the xfail marker should be removed.
"""

import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from src.app.main import create_app

UNKNOWN = "TRK-DOESNOTEXIST"


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "paths.db"))
    with TestClient(app) as test_client:
        yield test_client


def shipment_payload(**overrides):
    payload = {
        "customer_name": "Avery Customer",
        "customer_email": "avery@example.com",
        "address_line1": "42 Main Street",
        "city": "Ottawa",
        "region": "Ontario",
        "postal_code": "K1A 0B1",
        "country": "Canada",
        "contents": "Books",
        "estimated_delivery_at": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
    }
    return payload | overrides


def new_shipment(client, **overrides):
    response = client.post("/shipments", json=shipment_payload(**overrides))
    assert response.status_code == 201
    return response.json()["tracking_number"]


def new_driver(client, email="drive@example.com", capacity=5):
    response = client.post(
        "/drivers", json={"name": "Dana Driver", "email": email, "capacity": capacity}
    )
    assert response.status_code == 201
    return response.json()["id"]


def confirm(client, tracking_number, data=b"jpeg-bytes", content_type="image/jpeg"):
    return client.post(
        f"/shipments/{tracking_number}/confirmation",
        files={"photo": ("proof.jpg", data, content_type)},
    )


# --- Shipment tracking module -------------------------------------------------

def test_unknown_tracking_number_returns_404(client):
    assert client.get(f"/shipments/{UNKNOWN}").status_code == 404
    assert (
        client.post(f"/shipments/{UNKNOWN}/events", json={"status": "in_transit"}).status_code
        == 404
    )


def test_status_update_without_alert_keeps_location_and_lists_shipment(client):
    tracking_number = new_shipment(client)
    first = client.post(
        f"/shipments/{tracking_number}/events",
        json={"status": "in_transit", "location": "  Ottawa hub  "},
    )
    second = client.post(
        f"/shipments/{tracking_number}/events", json={"status": "out_for_delivery"}
    )
    assert first.json()["shipment"]["current_location"] == "Ottawa hub"
    assert second.json()["shipment"]["status"] == "out_for_delivery"
    assert second.json()["shipment"]["current_location"] == "Ottawa hub"
    assert client.get("/alerts").json() == []
    assert [s["tracking_number"] for s in client.get("/shipments").json()] == [
        tracking_number
    ]


def test_closed_shipment_rejects_tracking_updates(client):
    tracking_number = new_shipment(client)
    client.post(f"/shipments/{tracking_number}/events", json={"status": "failed"})
    response = client.post(
        f"/shipments/{tracking_number}/events", json={"status": "in_transit"}
    )
    assert response.status_code == 409


def test_blank_required_field_and_bad_email_are_rejected(client):
    assert client.post("/shipments", json=shipment_payload(city="   ")).status_code == 422
    assert (
        client.post("/shipments", json=shipment_payload(customer_email="no-at-sign"))
        .status_code
        == 422
    )


def test_optional_fields_are_trimmed_and_email_lowercased(client):
    response = client.post(
        "/shipments",
        json=shipment_payload(address_line2="  Unit 4 ", customer_email="AVERY@Example.com"),
    )
    assert response.json()["address_line2"] == "Unit 4"
    assert response.json()["customer_email"] == "avery@example.com"


# --- Driver delegation module -------------------------------------------------

def test_driver_registration_rules(client):
    new_driver(client, email="Dana@Example.com")
    assert [d["email"] for d in client.get("/drivers").json()] == ["dana@example.com"]
    duplicate = client.post(
        "/drivers", json={"name": "Other", "email": "dana@example.com"}
    )
    blank_name = client.post("/drivers", json={"name": "   ", "email": "b@example.com"})
    assert duplicate.status_code == 409
    assert blank_name.status_code == 422


def test_assignment_picks_driver_with_fewest_active_shipments(client):
    busy = new_driver(client, email="busy@example.com")
    free = new_driver(client, email="free@example.com")
    first = new_shipment(client)
    client.post(f"/shipments/{first}/override-driver", json={"driver_id": busy})
    second = new_shipment(client)
    assigned = client.post(f"/shipments/{second}/assign-driver")
    assert assigned.json()["driver"]["id"] == free


def test_assignment_errors(client):
    tracking_number = new_shipment(client)
    no_drivers = client.post(f"/shipments/{tracking_number}/assign-driver")
    unknown = client.post(f"/shipments/{UNKNOWN}/assign-driver")
    assert no_drivers.status_code == 409
    assert unknown.status_code == 404


def test_closed_shipment_cannot_be_assigned_or_overridden(client):
    driver_id = new_driver(client)
    tracking_number = new_shipment(client)
    client.post(f"/shipments/{tracking_number}/events", json={"status": "failed"})
    assert client.post(f"/shipments/{tracking_number}/assign-driver").status_code == 409
    assert (
        client.post(
            f"/shipments/{tracking_number}/override-driver", json={"driver_id": driver_id}
        ).status_code
        == 409
    )


def test_override_errors(client):
    tracking_number = new_shipment(client)
    missing_id = client.post(f"/shipments/{tracking_number}/override-driver", json={})
    unknown_driver = client.post(
        f"/shipments/{tracking_number}/override-driver", json={"driver_id": 999}
    )
    unknown_shipment = client.post(
        f"/shipments/{UNKNOWN}/override-driver", json={"driver_id": 1}
    )
    assert missing_id.status_code == 422
    assert unknown_driver.status_code == 404
    assert unknown_shipment.status_code == 404


# --- Delivery confirmation module ---------------------------------------------

def test_confirmation_rejects_empty_and_oversized_photos(client):
    tracking_number = new_shipment(client)
    empty = confirm(client, tracking_number, data=b"")
    oversized = confirm(client, tracking_number, data=b"0" * (10 * 1024 * 1024 + 1))
    assert empty.status_code == 422
    assert oversized.status_code == 422
    assert client.get(f"/shipments/{tracking_number}").json()["shipment"]["status"] == "ordered"


def test_confirmation_accepts_photo_at_size_limit(client):
    tracking_number = new_shipment(client)
    assert confirm(client, tracking_number, data=b"0" * (10 * 1024 * 1024)).status_code == 201


def test_confirmation_and_photo_for_unknown_or_unconfirmed_shipment(client):
    tracking_number = new_shipment(client)
    assert confirm(client, UNKNOWN).status_code == 404
    assert client.get(f"/shipments/{tracking_number}/confirmation/photo").status_code == 404
    assert client.get(f"/shipments/{UNKNOWN}/confirmation/photo").status_code == 404


def test_failed_shipment_cannot_be_confirmed(client):
    tracking_number = new_shipment(client)
    client.post(f"/shipments/{tracking_number}/events", json={"status": "failed"})
    assert confirm(client, tracking_number).status_code == 409


@pytest.mark.xfail(
    strict=True,
    reason="Defect D4: photo content is not checked, so any bytes labelled image/jpeg are accepted.",
)
def test_confirmation_rejects_non_image_content(client):
    tracking_number = new_shipment(client)
    response = confirm(client, tracking_number, data=b"#!/bin/sh\necho not an image\n")
    assert response.status_code == 422


# --- Alerts module ------------------------------------------------------------

def test_alerts_filter_and_default_message(client):
    tracking_number = new_shipment(client)
    client.post(f"/shipments/{tracking_number}/events", json={"status": "delayed"})
    unresolved = client.get("/alerts").json()
    everything = client.get("/alerts", params={"unresolved_only": "false"}).json()
    assert unresolved[0]["message"] == "Shipment marked delayed."
    assert everything == unresolved


# --- ETL pipeline ---------------------------------------------------------------

ETL_RECORD = {
    "customer_name": "Alice Smith",
    "customer_email": "alice@example.com",
    "address_line1": "123 Main St",
    "city": "Ottawa",
    "region": "Ontario",
    "postal_code": "K1A 0B1",
    "country": "Canada",
    "contents": "Electronics",
}


def test_etl_reports_invalid_date_and_non_object_records(client):
    bad_date = {**ETL_RECORD, "estimated_delivery_at": "next week"}
    response = client.post(
        "/etl/ingest", json={"data": json.dumps([bad_date, 1]), "format": "json"}
    )
    assert response.status_code == 200
    assert response.json()["loaded"] == 0
    assert response.json()["errors"] == 2


def test_etl_load_failure_is_reported_not_raised(client, monkeypatch):
    service = client.app.state.shipment_service

    def failing_create(_data):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(service, "create_shipment", failing_create)
    response = client.post("/etl/ingest", json={"data": json.dumps(ETL_RECORD)})
    assert response.status_code == 200
    assert response.json()["loaded"] == 0
    assert response.json()["error_details"] == ["Load record 1: database unavailable"]


@pytest.mark.xfail(
    strict=True,
    reason="Defect D1: an empty optional weight_kg in a CSV row raises a float conversion error.",
)
def test_etl_csv_row_with_blank_weight_is_loaded(client):
    csv_data = (
        "customer_name,customer_email,address_line1,city,region,postal_code,country,contents,weight_kg\n"
        "Alice Smith,alice@example.com,123 Main St,Ottawa,Ontario,K1A 0B1,Canada,Electronics,\n"
    )
    response = client.post("/etl/ingest", json={"data": csv_data, "format": "csv"})
    assert response.json()["loaded"] == 1


@pytest.mark.xfail(
    strict=True,
    reason="Defect D2: a non-string 'data' value raises an unhandled TypeError (HTTP 500).",
)
def test_etl_non_string_data_is_rejected_with_422(tmp_path):
    app = create_app(db_path=str(tmp_path / "etl.db"))
    with TestClient(app, raise_server_exceptions=False) as test_client:
        response = test_client.post("/etl/ingest", json={"data": [ETL_RECORD]})
    assert response.status_code == 422


@pytest.mark.xfail(
    strict=True,
    reason="Defect D3: an unknown 'format' value is silently treated as JSON.",
)
def test_etl_unknown_format_is_rejected(client):
    response = client.post(
        "/etl/ingest", json={"data": json.dumps(ETL_RECORD), "format": "xml"}
    )
    assert response.status_code == 422
