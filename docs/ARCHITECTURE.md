# System Architecture
## 1. Architectural Style
- Pattern: N-Tier Layered Architecture (API / Controller, Service, Repository, Database), with shared schemas in a separate models package.
- Rationale: Each layer has one job and only depends on the layer directly below it. HTTP concerns stay in the controller, business rules stay in the service, and SQL stays in the repository. This keeps the codebase easy to read for a small team, lets each layer be tested on its own, and means the database or web framework can be replaced later by changing a single layer. The application is small, so a single deployable unit (one container) is simpler to build, run, and grade than microservices.
## 2. Component Interaction Diagram (Mermaid)
```mermaid
flowchart LR
 Client["HTTP Client (browser, curl, TestClient)"] --> Main["Entry Point: src/app/main.py"]
 Main --> Controller["API / Controller Layer: src/app/api/routes.py"]
 Controller --> Service["Core Business Logic: src/app/services/item_service.py"]
 Service --> Repository["Data Access Layer: src/app/repositories/item_repository.py"]
 Repository --> DB[("SQLite database: app.db")]
 Models["Schemas / Models: src/app/models/item.py"] -.-> Controller
 Models -.-> Service
 Models -.-> Repository
```
## 3. Data Flow & Execution Lifecycle
1. Ingestion: An HTTP request reaches Uvicorn, which hands it to the FastAPI app created in `src/app/main.py`. FastAPI matches the path and method to a route in `src/app/api/routes.py`. For `POST /items`, the JSON body is parsed and validated against the `ItemCreate` Pydantic model; invalid bodies are rejected with `422` before any business logic runs.
2. Processing: The route receives an `ItemService` instance (created once at startup and injected with `Depends`) and calls it. The service applies the business rules: it trims whitespace, rejects blank names, and checks the repository for an existing item with the same name. Rule violations raise `InvalidItemError` or `DuplicateItemError`, which the controller converts to `422` or `409` responses.
3. Persistence & Response: The service calls `ItemRepository`, which opens a short-lived `sqlite3` connection, runs a parameterized SQL query against the `items` table, commits, and returns `Item` models. The controller returns these models, and FastAPI serializes them to JSON with the correct status code (`200` for reads, `201` for creation).
## 4. Architecture Decision Records (ADRs)
- ADR-01 (Use an N-Tier Layered Architecture): Context: the team needs a structure that is simple to understand, easy to divide between members, and easy to test. Chosen option: separate controller, service, and repository layers plus a shared models package, all in one deployable application. Trade-offs accepted: some extra files and boilerplate for a small feature set, and calls must pass through each layer even when the logic is trivial.
- ADR-02 (Use FastAPI for the web layer): Context: we need a Python REST framework with request validation and API documentation. Chosen option: FastAPI with Pydantic models and Uvicorn as the ASGI server, because it validates input from type hints, generates OpenAPI docs at `/docs` automatically, and ships a `TestClient` for integration tests. Trade-offs accepted: a dependency on Pydantic and Starlette, and fewer built-in features (admin panel, ORM) than a full framework such as Django.
- ADR-03 (Use SQLite through the standard library): Context: the project needs simple persistence with no extra infrastructure for development, testing, or grading. Chosen option: SQLite accessed with Python's built-in `sqlite3` module and hand-written SQL, with no ORM. Tests use a temporary database file per test. Trade-offs accepted: no support for many concurrent writers or horizontal scaling, data inside a container is lost when the container is removed unless a volume is mounted, and SQL is written by hand. Because all SQL lives in the repository layer, moving to PostgreSQL later only requires changing that layer.
