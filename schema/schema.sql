-- Shipping Processing System — Database Schema
-- SEG 4105, Phase 2 — Data Design

CREATE TABLE addresses (
    address_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    street          TEXT    NOT NULL,
    city            TEXT    NOT NULL,
    province        TEXT    NOT NULL,
    postal_code     TEXT    NOT NULL,
    country         TEXT    NOT NULL DEFAULT 'CA',
    latitude        REAL,
    longitude       REAL
);

CREATE TABLE users (
    user_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    email           TEXT    NOT NULL UNIQUE,
    password_hash   TEXT    NOT NULL,
    first_name      TEXT    NOT NULL,
    last_name       TEXT    NOT NULL,
    phone           TEXT,
    role            TEXT    NOT NULL CHECK (role IN ('customer','driver','warehouse','admin')),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE customers (
    customer_id         INTEGER PRIMARY KEY REFERENCES users(user_id),
    default_address_id  INTEGER REFERENCES addresses(address_id)
);

CREATE TABLE vehicles (
    vehicle_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    plate_number    TEXT    NOT NULL UNIQUE,
    make            TEXT    NOT NULL,
    model           TEXT    NOT NULL,
    year            INTEGER NOT NULL,
    capacity_kg     REAL    NOT NULL
);

CREATE TABLE drivers (
    driver_id           INTEGER PRIMARY KEY REFERENCES users(user_id),
    license_number      TEXT    NOT NULL UNIQUE,
    vehicle_id          INTEGER REFERENCES vehicles(vehicle_id),
    status              TEXT    NOT NULL DEFAULT 'off_duty'
                        CHECK (status IN ('available','on_delivery','off_duty')),
    current_latitude    REAL,
    current_longitude   REAL
);

CREATE TABLE warehouses (
    warehouse_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL,
    address_id      INTEGER NOT NULL REFERENCES addresses(address_id),
    manager_id      INTEGER REFERENCES users(user_id)
);

CREATE TABLE orders (
    order_id                INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id             INTEGER NOT NULL REFERENCES customers(customer_id),
    warehouse_id            INTEGER NOT NULL REFERENCES warehouses(warehouse_id),
    destination_address_id  INTEGER NOT NULL REFERENCES addresses(address_id),
    status                  TEXT    NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending','confirmed','packed',
                                              'in_transit','delivered','failed')),
    weight_kg               REAL,
    package_count           INTEGER NOT NULL DEFAULT 1,
    special_instructions    TEXT,
    estimated_delivery      TEXT,
    actual_delivery         TEXT,
    created_at              TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at              TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE packing_lists (
    packing_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id                INTEGER NOT NULL REFERENCES orders(order_id),
    warehouse_employee_id   INTEGER NOT NULL REFERENCES users(user_id),
    packed_at               TEXT,
    confirmed               INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE shipments (
    shipment_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id        INTEGER NOT NULL REFERENCES orders(order_id),
    driver_id       INTEGER NOT NULL REFERENCES drivers(driver_id),
    assigned_by     INTEGER REFERENCES users(user_id),
    assignment_type TEXT    NOT NULL DEFAULT 'auto'
                    CHECK (assignment_type IN ('auto','manual_override')),
    status          TEXT    NOT NULL DEFAULT 'assigned'
                    CHECK (status IN ('assigned','picked_up','in_transit',
                                      'delivered','failed')),
    pickup_time     TEXT,
    delivery_time   TEXT,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE shipment_tracking (
    tracking_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id     INTEGER NOT NULL REFERENCES shipments(shipment_id),
    status          TEXT    NOT NULL,
    latitude        REAL,
    longitude       REAL,
    recorded_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    notes           TEXT
);

CREATE TABLE delivery_confirmations (
    confirmation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id     INTEGER NOT NULL UNIQUE REFERENCES shipments(shipment_id),
    photo_url       TEXT,
    signature_url   TEXT,
    recipient_name  TEXT,
    outcome         TEXT    NOT NULL CHECK (outcome IN ('success','failed','partial')),
    notes           TEXT,
    confirmed_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE alerts (
    alert_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    shipment_id     INTEGER NOT NULL REFERENCES shipments(shipment_id),
    alert_type      TEXT    NOT NULL CHECK (alert_type IN ('delay','failure','exception')),
    message         TEXT    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    resolved_at     TEXT,
    resolved_by     INTEGER REFERENCES users(user_id)
);

-- Indexes for common queries
CREATE INDEX idx_orders_customer     ON orders(customer_id);
CREATE INDEX idx_orders_status       ON orders(status);
CREATE INDEX idx_shipments_order     ON shipments(order_id);
CREATE INDEX idx_shipments_driver    ON shipments(driver_id);
CREATE INDEX idx_shipments_status    ON shipments(status);
CREATE INDEX idx_tracking_shipment   ON shipment_tracking(shipment_id);
CREATE INDEX idx_alerts_shipment     ON alerts(shipment_id);
CREATE INDEX idx_drivers_status      ON drivers(status);
