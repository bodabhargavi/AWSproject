# Contract-Driven Enterprise Event Mesh

The Member 1 branch provides the shared event envelope, producer API, versioned JSON Schema contracts, and local validation. It starts without AWS credentials and includes an event publishing form in the dashboard.

## Phase 1 scope

`POST /api/events` accepts `eventType`, optional `schemaVersion` (default `1.0`), `source`, and `detail`. The producer creates a UUID and UTC timestamp, validates the complete envelope against a contract, then publishes through an injected event bus interface. Unsupported contracts and invalid payloads are rejected before publication. Local validation outcomes are available from `GET /api/validation-logs`.

The four event types are supported; `OrderCreated` has versions `1.0` and `2.0`, and the remaining types have version `1.0`. Contract schemas live under `contracts/`. The Member 1 branch wires a simple local event bus; Member 2's routing event bus is connected on the integrated branch. No AWS connectivity or SDK is configured.

## Architecture

`backend/app.py` builds the FastAPI application and wires `LocalServices`. `infrastructure/interfaces/services.py` defines infrastructure-independent service boundaries. `infrastructure/local/adapters.py` supplies in-memory local foundations for event bus, queue service, repository, notification service, and permissions. Business logic can depend on these interfaces while future infrastructure adapters remain isolated under `infrastructure/aws/`.

The Phase 1 in-memory adapters are architectural foundations, not durable event processing. SQLite and complete event workflows are planned in later phases.

## Project structure

```text
backend/                 FastAPI app, configuration, shared models/constants
frontend/                Dashboard shell and static assets
infrastructure/interfaces/ Service boundaries
infrastructure/local/    Credential-free local adapters
infrastructure/aws/      Reserved for future isolated AWS adapters
contracts/               Reserved for versioned contracts (Phase 2)
data/                    Reserved for local database (Phase 6)
logs/                    Local log output location
tests/                   Automated tests
spec.md                  Full project specification
```

## Install and run

Requires Python 3.11 or newer.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
```

Open <http://localhost:8000>. The API health endpoint is <http://localhost:8000/api/health>; interactive API documentation is at <http://localhost:8000/docs>.

Set `EVENT_MESH_ENVIRONMENT` to label the local environment. `EVENT_MESH_ADAPTER_MODE` defaults to `local`; Phase 1 rejects any other value because cloud adapters are not implemented.

## Tests

Run the available suite with `pytest`. Phase 1 tests cover application startup, health, frontend serving, and local service wiring. Later phases will add event and end-to-end tests.
