# Contract-Driven Enterprise Event Mesh

Phase 1 establishes the locally hosted application foundation for a contract-driven event mesh. The current app starts without AWS credentials and serves an initial operations dashboard, health endpoint, shared event types, service interfaces, and credential-free local adapter implementations.

## Phase 1 scope

Included: FastAPI setup, local adapter selection, adapter/service boundaries, common models and constants, the initial responsive frontend layout, and a health endpoint. The dashboard explicitly labels metrics as unavailable until later phases provide real event data.

Not implemented yet: event contracts and validation, publishing APIs, routing, operational queue behavior, consumers, SQLite persistence, retries, DLQ, replay, and dashboard metrics. These belong to later phases in `spec.md`. No AWS connectivity or SDK is configured.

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
