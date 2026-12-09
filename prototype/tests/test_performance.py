"""Part 10 dynamic analysis: Phase 1 performance requirements under load.

Phase 1 requires shipment status to appear within 20 seconds of a change and
driver assignment within 20 minutes of an order being ready for dispatch, at
the company's average daily shipment volume. Phase 1 does not state that
volume, so the test uses PERF_SHIPMENTS (default 500) shipments shared by
PERF_DRIVERS (default 25) drivers. Set both environment variables to the
company's real figures when they are known.
"""

import os
import time
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from src.app.main import create_app

SHIPMENTS = int(os.getenv("PERF_SHIPMENTS", "500"))
DRIVERS = int(os.getenv("PERF_DRIVERS", "25"))
STATUS_LIMIT_S = 20
ASSIGNMENT_LIMIT_S = 20 * 60


def test_status_and_assignment_times_at_daily_volume(tmp_path, record_property):
    capacity = min(100, -(-SHIPMENTS // DRIVERS))  # enough capacity for every shipment
    eta = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    status_times, assignment_times = [], []

    with TestClient(create_app(db_path=str(tmp_path / "load.db"))) as client:
        for i in range(DRIVERS):
            client.post(
                "/drivers",
                json={"name": f"Driver {i}", "email": f"driver{i}@example.com", "capacity": capacity},
            )
        tracking_numbers = [
            client.post(
                "/shipments",
                json={
                    "customer_name": f"Customer {i}",
                    "customer_email": f"customer{i}@example.com",
                    "address_line1": f"{i} Main Street",
                    "city": "Ottawa",
                    "region": "Ontario",
                    "postal_code": "K1A 0B1",
                    "country": "Canada",
                    "contents": "Parcel",
                    "estimated_delivery_at": eta,
                },
            ).json()["tracking_number"]
            for i in range(SHIPMENTS)
        ]

        for tracking_number in tracking_numbers:
            # status change -> visible to a customer tracking request
            start = time.perf_counter()
            client.post(
                f"/shipments/{tracking_number}/events",
                json={"status": "ready_for_shipment", "location": "Ottawa warehouse"},
            )
            seen = client.get(f"/shipments/{tracking_number}").json()["shipment"]["status"]
            status_times.append(time.perf_counter() - start)
            assert seen == "ready_for_shipment"

            # ready for dispatch -> driver assigned
            start = time.perf_counter()
            assigned = client.post(f"/shipments/{tracking_number}/assign-driver")
            assignment_times.append(time.perf_counter() - start)
            assert assigned.status_code == 200

        counts = {}
        for shipment in client.get("/shipments").json():
            counts[shipment["driver"]["id"]] = counts.get(shipment["driver"]["id"], 0) + 1

    record_property("shipments", SHIPMENTS)
    record_property("drivers", DRIVERS)
    record_property("status_max_s", round(max(status_times), 4))
    record_property("status_mean_s", round(sum(status_times) / len(status_times), 4))
    record_property("assignment_max_s", round(max(assignment_times), 4))
    record_property("assignment_mean_s", round(sum(assignment_times) / len(assignment_times), 4))
    record_property("shipments_per_driver_min", min(counts.values()))
    record_property("shipments_per_driver_max", max(counts.values()))

    assert max(status_times) < STATUS_LIMIT_S
    assert max(assignment_times) < ASSIGNMENT_LIMIT_S
    assert len(counts) == DRIVERS  # workload is spread across every driver
