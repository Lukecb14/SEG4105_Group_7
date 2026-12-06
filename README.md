# Shipping Management API

A FastAPI and SQLite backend for shipment tracking, driver assignment, delivery
confirmation, and operational alerts. Interactive API documentation is available
at `/docs`.

## Run locally

Requires Python 3.12 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
uvicorn src.app.main:app --reload
```

By default, the database is `app.db` in the current directory. Set
`APP_DB_PATH` to choose another SQLite file. The database and tables are
initialized automatically when the app starts.

## API user guide

Create a shipment using `POST /shipments` with customer, delivery-address,
contents, and estimated-delivery details. Save the returned `tracking_number`.
Use `GET /shipments/{tracking_number}` to retrieve the shipment and its complete
tracking-event history. `GET /shipments` lists shipments.

Register drivers with `POST /drivers` and list them with `GET /drivers`.
`POST /shipments/{tracking_number}/assign-driver` automatically selects an
active driver with available capacity and the fewest active shipments. An
explicit driver can be selected using
`POST /shipments/{tracking_number}/override-driver` with
`{"driver_id": 1}`.

Record progress with `POST /shipments/{tracking_number}/events`. For example:

```json
{
  "status": "in_transit",
  "location": "Ottawa sorting facility",
  "notes": "Departed the warehouse"
}
```

Statuses are `ordered`, `processing`, `ready_for_shipment`, `in_transit`,
`out_for_delivery`, `delivered`, `delayed`, and `failed`. Delay and failure
updates create alerts, which are listed by `GET /alerts` (unresolved alerts
only by default). Delivered status is set by the delivery-confirmation endpoint,
not by a regular tracking update.

Drivers can submit a photo as multipart form data to
`POST /shipments/{tracking_number}/confirmation` using the `photo` field and
optional `notes`. JPEG, PNG, WebP, and GIF images up to 10 MB are stored in
SQLite. The response includes a `photo_url` for retrieval.

The override endpoint is an administrative operation, but this starter backend
does not implement user authentication or role-based authorization. Deploy it
behind an authenticated service before exposing management operations.

## Test with Postman

Import [Shipping_Management_API.postman_collection.json](postman/Shipping_Management_API.postman_collection.json)
in Postman and start the API. The collection defaults to
`http://127.0.0.1:8000`; change its `baseUrl` collection variable if needed.
Run the folders in order. The requests save driver IDs and tracking numbers
automatically. For delivery confirmation, select a local JPEG, PNG, WebP, or
GIF image in the `photo` form-data field before sending the request.

## Technical documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [Software Components and API reference](docs/COMPONENTS.md)
- [Development Methodology](docs/METHODOLOGY.md)

## Run with Docker

```bash
docker build -t shipping-management-api:1.0 .
docker run --rm -p 8080:8000 \
  -e APP_DB_PATH=/data/app.db \
  -v shipping-data:/data \
  shipping-management-api:1.0
```

The mounted volume keeps the SQLite database across container restarts. Then
open `http://localhost:8080/docs`.
