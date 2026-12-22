# Contract-Driven Enterprise Event Mesh

The local application combines Member 1's shared event contract and FastAPI foundation, Member 2's event bus, routing rules, and queue manager, and Member 3's consumers, SQLite persistence, replay, and monitoring APIs. It runs without AWS credentials.

## Local event flow

Member 1 creates and validates event envelopes. Member 2 publishes and routes events using `event_bus.event_bus.publish_event`. Member 3 consumes the designated Member 2 queues through `receive_event`, `acknowledge_event`, and `reject_event`; stores attempts and the original envelope in SQLite; and submits replay through the same event bus adapter.

The four consumer handlers are `OrderConsumer`, `DeliveryConsumer`, `NotificationConsumer`, and `CancellationConsumer`. Processing failures are retried up to three deliveries before the event is persisted to the local dead-letter table. Member 2's queue manager exposes read-only pending and in-flight counts for monitoring.

`POST /api/events` creates and validates events against the JSON Schema contracts under `contracts/`, then publishes through Member 2's shared event bus. Missing event IDs and timestamps are generated as UUID and UTC values. Validation success/failure outcomes are stored in SQLite and exposed by `GET /api/validation-logs`.

## Architecture

`backend/app.py` wires producer validation, the Member 3 API, and SQLite to Member 2's shared event bus, routing, and queues. `backend/integration/member2_adapters.py` is the adapter boundary. `backend/database/models.py` defines the repository protocol and `SQLiteRepository` implements it using Python's SQLite interface.

SQLite uses `data/event_mesh.db` by default. No AWS SDK, credentials, DynamoDB, SQS, or CloudWatch connection is configured. The old Member 1 local adapter module remains part of the foundation but is not used by the integrated app.

## Project structure

```text
backend/consumers/       Four independent queue consumers
backend/producer/        Event envelope creation and publication
backend/validation/      Versioned JSON Schema registry and validation
backend/database/        SQLite connection, records, and repository
backend/integration/     Adapters to Member 2's bus and queue modules
backend/api/             Consumer, traceability, archive, DLQ, and replay APIs
backend/replay/          Event replay through the shared bus
frontend/                Live monitoring dashboard
event_bus/, routing/, queues/  Member 2 shared bus and routing implementation
contracts/               Versioned JSON Schema contracts
data/event_mesh.db       Local SQLite database, created at runtime
tests/                   Unit, integration, and API tests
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

Set `EVENT_MESH_ENVIRONMENT` to label the local environment. `EVENT_MESH_ADAPTER_MODE` must remain `local`. The API exposes consumer processing, processing logs, event history, archive, DLQ, replay, and statistics under `/api/`; OpenAPI docs are at `/docs`.

## Tests

Run the suite with `python -m pytest -q`. Tests cover Member 2 routing and queues, SQLite persistence, all four consumers, retry/DLQ behavior, shared-bus replay, and API responses.
