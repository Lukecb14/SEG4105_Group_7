"""SQLite data access for the shipping domain."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime

from ..models import (
    DeliveryConfirmation,
    Driver,
    Shipment,
    ShipmentAlert,
    ShipmentStatus,
    TrackingEvent,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS drivers (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL,
    email    TEXT NOT NULL UNIQUE,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    is_active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS shipments (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_number       TEXT NOT NULL UNIQUE,
    customer_name         TEXT NOT NULL,
    customer_email        TEXT NOT NULL,
    address_line1         TEXT NOT NULL,
    address_line2         TEXT,
    city                  TEXT NOT NULL,
    region                TEXT NOT NULL,
    postal_code           TEXT NOT NULL,
    country               TEXT NOT NULL,
    contents              TEXT NOT NULL,
    weight_kg             REAL,
    status                TEXT NOT NULL,
    current_location      TEXT,
    estimated_delivery_at TEXT NOT NULL,
    actual_delivered_at   TEXT,
    driver_id             INTEGER REFERENCES drivers(id),
    created_at            TEXT NOT NULL,
    updated_at            TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tracking_events (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id    INTEGER NOT NULL REFERENCES shipments(id),
    status         TEXT NOT NULL,
    location       TEXT,
    notes          TEXT,
    created_at     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS delivery_confirmations (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id        INTEGER NOT NULL UNIQUE REFERENCES shipments(id),
    delivered_at       TEXT NOT NULL,
    photo_filename     TEXT NOT NULL,
    photo_content_type TEXT NOT NULL,
    photo_data         BLOB NOT NULL,
    notes              TEXT
);
CREATE TABLE IF NOT EXISTS shipment_alerts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id INTEGER NOT NULL REFERENCES shipments(id),
    alert_type  TEXT NOT NULL,
    message     TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    resolved_at TEXT
);
"""

_SHIPMENT_SELECT = """
SELECT s.*, d.id AS d_id, d.name AS d_name, d.email AS d_email,
       d.capacity AS d_capacity, d.is_active AS d_is_active
FROM shipments s
LEFT JOIN drivers d ON d.id = s.driver_id
"""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _driver(row: sqlite3.Row) -> Driver:
    return Driver(
        id=row["id"],
        name=row["name"],
        email=row["email"],
        capacity=row["capacity"],
        is_active=bool(row["is_active"]),
    )


def _shipment(row: sqlite3.Row) -> Shipment:
    driver = None
    if row["d_id"] is not None:
        driver = Driver(
            id=row["d_id"],
            name=row["d_name"],
            email=row["d_email"],
            capacity=row["d_capacity"],
            is_active=bool(row["d_is_active"]),
        )
    fields = dict(row)
    for key in (
        "id",
        "driver_id",
        "d_id",
        "d_name",
        "d_email",
        "d_capacity",
        "d_is_active",
    ):
        fields.pop(key)
    fields["driver"] = driver
    return Shipment(**fields)


class ShipmentRepository:
    """Stores shipment records and their related operational data."""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        with closing(self._connect()) as conn, conn:
            conn.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def create_driver(self, name: str, email: str, capacity: int) -> Driver:
        with closing(self._connect()) as conn, conn:
            cursor = conn.execute(
                "INSERT INTO drivers (name, email, capacity) VALUES (?, ?, ?)",
                (name, email, capacity),
            )
            row = conn.execute(
                "SELECT * FROM drivers WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _driver(row)

    def list_drivers(self) -> list[Driver]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT * FROM drivers ORDER BY id").fetchall()
        return [_driver(row) for row in rows]

    def create_shipment(
        self, tracking_number: str, values: dict[str, object]
    ) -> Shipment:
        created_at = _now()
        with closing(self._connect()) as conn, conn:
            cursor = conn.execute(
                """
                INSERT INTO shipments (
                    tracking_number, customer_name, customer_email,
                    address_line1, address_line2, city, region, postal_code,
                    country, contents, weight_kg, status, estimated_delivery_at,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tracking_number,
                    values["customer_name"],
                    values["customer_email"],
                    values["address_line1"],
                    values["address_line2"],
                    values["city"],
                    values["region"],
                    values["postal_code"],
                    values["country"],
                    values["contents"],
                    values["weight_kg"],
                    ShipmentStatus.ORDERED.value,
                    values["estimated_delivery_at"],
                    created_at,
                    created_at,
                ),
            )
            shipment_id = cursor.lastrowid
            conn.execute(
                """
                INSERT INTO tracking_events (shipment_id, status, notes, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    shipment_id,
                    ShipmentStatus.ORDERED.value,
                    "Shipment created.",
                    created_at,
                ),
            )
            row = conn.execute(
                _SHIPMENT_SELECT + " WHERE s.id = ?", (shipment_id,)
            ).fetchone()
        return _shipment(row)

    def list_shipments(self) -> list[Shipment]:
        with closing(self._connect()) as conn:
            rows = conn.execute(_SHIPMENT_SELECT + " ORDER BY s.id").fetchall()
        return [_shipment(row) for row in rows]

    def get_shipment(self, tracking_number: str) -> Shipment | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                _SHIPMENT_SELECT + " WHERE s.tracking_number = ?",
                (tracking_number,),
            ).fetchone()
        return _shipment(row) if row else None

    def get_shipment_id(self, tracking_number: str) -> int | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT id FROM shipments WHERE tracking_number = ?",
                (tracking_number,),
            ).fetchone()
        return row["id"] if row else None

    def list_events(self, shipment_id: int) -> list[TrackingEvent]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, status, location, notes, created_at
                FROM tracking_events WHERE shipment_id = ? ORDER BY id
                """,
                (shipment_id,),
            ).fetchall()
        return [TrackingEvent(**dict(row)) for row in rows]

    def add_tracking_event(
        self,
        shipment_id: int,
        status: ShipmentStatus,
        location: str | None,
        notes: str | None,
        create_alert: bool,
    ) -> Shipment:
        created_at = _now()
        delivered_at = created_at if status == ShipmentStatus.DELIVERED else None
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                UPDATE shipments
                SET status = ?, current_location = COALESCE(?, current_location),
                    actual_delivered_at = COALESCE(?, actual_delivered_at),
                    updated_at = ?
                WHERE id = ?
                """,
                (status.value, location, delivered_at, created_at, shipment_id),
            )
            conn.execute(
                """
                INSERT INTO tracking_events (shipment_id, status, location, notes, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (shipment_id, status.value, location, notes, created_at),
            )
            if create_alert:
                conn.execute(
                    """
                    INSERT INTO shipment_alerts
                        (shipment_id, alert_type, message, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        shipment_id,
                        status.value,
                        notes or f"Shipment marked {status.value}.",
                        created_at,
                    ),
                )
            row = conn.execute(
                _SHIPMENT_SELECT + " WHERE s.id = ?", (shipment_id,)
            ).fetchone()
        return _shipment(row)

    def assign_driver(self, shipment_id: int, driver_id: int | None) -> Shipment | None:
        with closing(self._connect()) as conn:
            conn.execute("BEGIN IMMEDIATE")
            if driver_id is None:
                candidates = conn.execute(
                    """
                    SELECT d.id, COUNT(s.id) AS active_count
                    FROM drivers d
                    LEFT JOIN shipments s
                      ON s.driver_id = d.id
                     AND s.status NOT IN (?, ?)
                      AND s.id != ?
                    WHERE d.is_active = 1
                    GROUP BY d.id
                    HAVING active_count < d.capacity
                    ORDER BY active_count, d.id
                    """,
                    (
                        ShipmentStatus.DELIVERED.value,
                        ShipmentStatus.FAILED.value,
                        shipment_id,
                    ),
                ).fetchall()
                if not candidates:
                    conn.rollback()
                    return None
                driver_id = candidates[0]["id"]
            driver_row = conn.execute(
                "SELECT * FROM drivers WHERE id = ? AND is_active = 1", (driver_id,)
            ).fetchone()
            if driver_row is None:
                conn.rollback()
                return None
            shipment = conn.execute(
                "SELECT status FROM shipments WHERE id = ?", (shipment_id,)
            ).fetchone()
            if shipment is None:
                conn.rollback()
                return None
            now = _now()
            conn.execute(
                "UPDATE shipments SET driver_id = ?, updated_at = ? WHERE id = ?",
                (driver_id, now, shipment_id),
            )
            conn.execute(
                """
                INSERT INTO tracking_events (shipment_id, status, notes, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    shipment_id,
                    shipment["status"],
                    f"Assigned driver: {driver_row['name']}.",
                    now,
                ),
            )
            row = conn.execute(
                _SHIPMENT_SELECT + " WHERE s.id = ?", (shipment_id,)
            ).fetchone()
            conn.commit()
        return _shipment(row)

    def add_confirmation(
        self,
        shipment_id: int,
        photo_filename: str,
        photo_content_type: str,
        photo_data: bytes,
        notes: str | None,
    ) -> None:
        delivered_at = _now()
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO delivery_confirmations (
                    shipment_id, delivered_at, photo_filename, photo_content_type,
                    photo_data, notes
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    shipment_id,
                    delivered_at,
                    photo_filename,
                    photo_content_type,
                    photo_data,
                    notes,
                ),
            )
            conn.execute(
                """
                UPDATE shipments SET status = ?, actual_delivered_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (ShipmentStatus.DELIVERED.value, delivered_at, delivered_at, shipment_id),
            )
            conn.execute(
                """
                INSERT INTO tracking_events (shipment_id, status, notes, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (shipment_id, ShipmentStatus.DELIVERED.value, notes, delivered_at),
            )

    def get_confirmation(self, shipment_id: int) -> DeliveryConfirmation | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                """
                SELECT c.id, s.tracking_number, c.delivered_at, c.notes
                FROM delivery_confirmations c
                JOIN shipments s ON s.id = c.shipment_id
                WHERE c.shipment_id = ?
                """,
                (shipment_id,),
            ).fetchone()
        if row is None:
            return None
        return DeliveryConfirmation(
            id=row["id"],
            tracking_number=row["tracking_number"],
            delivered_at=row["delivered_at"],
            photo_url=f"/shipments/{row['tracking_number']}/confirmation/photo",
            notes=row["notes"],
        )

    def get_confirmation_photo(
        self, shipment_id: int
    ) -> tuple[bytes, str, str] | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                """
                SELECT photo_data, photo_content_type, photo_filename
                FROM delivery_confirmations WHERE shipment_id = ?
                """,
                (shipment_id,),
            ).fetchone()
        if row is None:
            return None
        return row["photo_data"], row["photo_content_type"], row["photo_filename"]

    def list_alerts(self, unresolved_only: bool) -> list[ShipmentAlert]:
        condition = "WHERE a.resolved_at IS NULL" if unresolved_only else ""
        with closing(self._connect()) as conn:
            rows = conn.execute(
                f"""
                SELECT a.id, s.tracking_number, a.alert_type, a.message,
                       a.created_at, a.resolved_at
                FROM shipment_alerts a
                JOIN shipments s ON s.id = a.shipment_id
                {condition}
                ORDER BY a.id
                """
            ).fetchall()
        return [ShipmentAlert(**dict(row)) for row in rows]
