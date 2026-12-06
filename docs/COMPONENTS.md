# Software Components and API Reference

## Components

| Component | Responsibility |
|---|---|
| `src/app/main.py` | Creates the FastAPI application and wires services to the configured SQLite database. |
| `src/app/api/routes.py` | HTTP endpoints, request validation, and mapping domain errors to HTTP responses. |
| `src/app/services/shipment_service.py` | Shipment lifecycle rules, assignment orchestration, and confirmation validation. |
| `src/app/repositories/shipment_repository.py` | SQLite schema initialization and all shipping-domain queries and writes. |
| `src/app/models/shipment.py` | Request and response schemas, shipment statuses, and tracking models. |
| `src/app/services/item_service.py` / `src/app/repositories/item_repository.py` | Retained example item resource. |
| `tests/test_shipping_api.py` | End-to-end API and SQLite persistence tests for shipping workflows. |
| `postman/Shipping_Management_API.postman_collection.json` | Importable Postman requests for the API, including happy paths and expected error cases. |

## Endpoints

| Method and path | Description |
|---|---|
| `GET /health` | Liveness check. |
| `POST /drivers` | Register a driver with a name, email, and shipment capacity. |
| `GET /drivers` | List drivers. |
| `POST /shipments` | Create a shipment and its initial tracking event. |
| `GET /shipments` | List shipments. |
| `GET /shipments/{tracking_number}` | Get shipment details and tracking history. |
| `POST /shipments/{tracking_number}/events` | Record a status, optional location, and notes. |
| `POST /shipments/{tracking_number}/assign-driver` | Automatically assign an available driver. |
| `POST /shipments/{tracking_number}/override-driver` | Assign a specified active driver, including an override beyond capacity. Body: `{"driver_id": 1}`. |
| `POST /shipments/{tracking_number}/confirmation` | Accept an image (`photo`, multipart form field) and optional notes; mark delivered. |
| `GET /shipments/{tracking_number}/confirmation/photo` | Retrieve the delivery image. |
| `GET /alerts?unresolved_only=true` | List shipment delay/failure alerts. Set false to include all alerts. |

The existing item example is also available at `GET /items` and `POST /items`.

## Data and errors

Shipment statuses are `ordered`, `processing`, `ready_for_shipment`,
`in_transit`, `out_for_delivery`, `delivered`, `delayed`, and `failed`.
Shipment responses include customer contact, delivery address, current
location, estimated and actual delivery times, and any assigned driver.
Tracking events and alerts are timestamped. Delivery proof is stored as a
SQLite BLOB and limited to JPEG, PNG, WebP, or GIF files up to 10 MB each.

The API returns `404` for missing shipments or photos, `409` for duplicate
drivers, exhausted driver capacity, or invalid lifecycle operations, and `422`
for invalid request data or image uploads. A shipment cannot be marked
delivered through a normal tracking event; it must have a delivery confirmation.

`APP_DB_PATH` selects the SQLite file; the default is `app.db`. FastAPI provides
interactive documentation at `/docs` and an OpenAPI document at `/openapi.json`.
Authentication and role-based authorization are not part of this backend yet;
protect management operations with an authenticated gateway before deployment.

## Manual Postman testing

Import the collection at `postman/Shipping_Management_API.postman_collection.json`
and run its folders in order. Its default `baseUrl` is
`http://127.0.0.1:8000`. Postman scripts save driver and tracking IDs between
requests. Select a local supported image in the delivery confirmation form-data
field before sending that request. The collection includes the original item
endpoints, shipment lifecycle, assignment and override, delay/failure alerts,
photo confirmation, and expected `404`, `409`, and `422` responses.
