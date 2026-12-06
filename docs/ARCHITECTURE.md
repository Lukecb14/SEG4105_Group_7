# System Architecture

## Architectural style

The service uses a layered architecture: FastAPI routes validate HTTP requests,
services enforce shipping workflows, and repositories own SQLite access.
Pydantic schemas are shared between the layers. SQLite is initialized at
application startup and is selected with `APP_DB_PATH`.

```mermaid
flowchart LR
 Client["Web/mobile client or API consumer"] --> API["FastAPI routes"]
 API --> Service["ItemService / ShipmentService"]
 Service --> Repo["ItemRepository / ShipmentRepository"]
 Repo --> DB[("SQLite: items, drivers, shipments, tracking_events, delivery_confirmations, shipment_alerts")]
 Models["Pydantic schemas"] -.-> API
 Models -.-> Service
 Models -.-> Repo
```

## Shipment workflow

1. A shipment is created with the customer's contact information, delivery
   address, shipment contents, and estimated delivery date. A unique tracking
   number and initial `ordered` event are created together.
2. Driver assignment selects an active driver with free capacity and the fewest
   active shipments. An explicit assignment is available for management
   overrides. Both actions are recorded in the shipment event history.
3. Tracking updates change shipment status and optional location while
   appending an immutable event. `delayed` and `failed` updates create alerts.
4. Delivery confirmation stores image bytes and metadata in SQLite, marks the
   shipment delivered, and appends the final tracking event in one transaction.

The API currently has no authentication or role-based authorization. The
management override and operational endpoints must be protected by an
authenticated gateway before deployment to untrusted clients.

## Persistence

`ShipmentRepository` uses the Python standard-library `sqlite3` module and
parameterized queries. Foreign keys connect drivers, shipments, tracking events,
delivery confirmations, and alerts. Each operation uses a short-lived database
connection. SQLite is appropriate for local development and a modest single
service deployment; a higher-write-volume deployment may require a server
database.

The `items` table and endpoints remain as a minimal example of the original
layered API.
