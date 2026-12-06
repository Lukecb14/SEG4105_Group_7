"""Integration tests for the shipping API and SQLite persistence."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from src.app.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "shipping.db"))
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
        "estimated_delivery_at": (
            datetime.now(UTC) + timedelta(days=3)
        ).isoformat(),
    }
    return payload | overrides


def create_shipment(client, **overrides):
    response = client.post("/shipments", json=shipment_payload(**overrides))
    assert response.status_code == 201
    return response.json()


def test_shipment_tracking_events_and_alerts(client):
    shipment = create_shipment(client)
    tracking_number = shipment["tracking_number"]

    tracking = client.get(f"/shipments/{tracking_number}")
    assert tracking.status_code == 200
    assert tracking.json()["shipment"]["status"] == "ordered"
    assert len(tracking.json()["events"]) == 1

    update = client.post(
        f"/shipments/{tracking_number}/events",
        json={
            "status": "delayed",
            "location": "Ottawa sorting facility",
            "notes": "Weather delay",
        },
    )
    assert update.status_code == 200
    assert update.json()["shipment"]["current_location"] == "Ottawa sorting facility"
    assert update.json()["events"][-1]["status"] == "delayed"

    alerts = client.get("/alerts")
    assert alerts.status_code == 200
    assert alerts.json()[0]["message"] == "Weather delay"
    assert alerts.json()[0]["tracking_number"] == tracking_number


def test_failed_shipment_creates_alert(client):
    shipment = create_shipment(client)
    tracking_number = shipment["tracking_number"]
    response = client.post(
        f"/shipments/{tracking_number}/events",
        json={"status": "failed", "notes": "Customer not available"},
    )

    assert response.status_code == 200
    assert response.json()["shipment"]["status"] == "failed"
    alerts = client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "failed"


def test_driver_capacity_and_manual_override(client):
    driver = client.post(
        "/drivers",
        json={"name": "Casey Driver", "email": "casey@example.com", "capacity": 1},
    )
    assert driver.status_code == 201
    first = create_shipment(client)
    second = create_shipment(client, customer_email="another@example.com")

    assigned = client.post(f"/shipments/{first['tracking_number']}/assign-driver")
    assert assigned.status_code == 200
    assert assigned.json()["driver"]["id"] == driver.json()["id"]

    no_capacity = client.post(f"/shipments/{second['tracking_number']}/assign-driver")
    assert no_capacity.status_code == 409

    overridden = client.post(
        f"/shipments/{second['tracking_number']}/override-driver",
        json={"driver_id": driver.json()["id"]},
    )
    assert overridden.status_code == 200
    assert overridden.json()["driver"]["id"] == driver.json()["id"]


def test_delivery_confirmation_stores_photo_and_marks_delivered(client):
    shipment = create_shipment(client)
    tracking_number = shipment["tracking_number"]
    response = client.post(
        f"/shipments/{tracking_number}/confirmation",
        files={"photo": ("door.jpg", b"sample-image-bytes", "image/jpeg")},
        data={"notes": "Left at the front door"},
    )
    assert response.status_code == 201
    confirmation = response.json()
    assert confirmation["tracking_number"] == tracking_number

    photo = client.get(confirmation["photo_url"])
    assert photo.status_code == 200
    assert photo.content == b"sample-image-bytes"
    assert photo.headers["content-type"] == "image/jpeg"

    tracking = client.get(f"/shipments/{tracking_number}").json()
    assert tracking["shipment"]["status"] == "delivered"
    assert tracking["shipment"]["actual_delivered_at"] is not None
    assert tracking["events"][-1]["status"] == "delivered"

    duplicate = client.post(
        f"/shipments/{tracking_number}/confirmation",
        files={"photo": ("door.jpg", b"another-image", "image/jpeg")},
    )
    assert duplicate.status_code == 409


def test_delivery_requires_image_and_confirmation_for_delivered_status(client):
    shipment = create_shipment(client)
    tracking_number = shipment["tracking_number"]
    invalid_photo = client.post(
        f"/shipments/{tracking_number}/confirmation",
        files={"photo": ("proof.svg", b"<svg></svg>", "image/svg+xml")},
    )
    direct_delivery = client.post(
        f"/shipments/{tracking_number}/events",
        json={"status": "delivered"},
    )

    assert invalid_photo.status_code == 422
    assert direct_delivery.status_code == 409
    assert (
        client.get(f"/shipments/{tracking_number}").json()["shipment"]["status"]
        == "ordered"
    )


def test_shipment_data_persists_across_app_instances(tmp_path):
    db_path = str(tmp_path / "persistent.db")
    with TestClient(create_app(db_path=db_path)) as first_client:
        shipment = create_shipment(first_client)

    with TestClient(create_app(db_path=db_path)) as second_client:
        response = second_client.get(f"/shipments/{shipment['tracking_number']}")

    assert response.status_code == 200
    assert response.json()["shipment"]["customer_name"] == "Avery Customer"
