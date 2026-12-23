# Contract-Driven Enterprise Event Mesh

The application combines Member 1's shared event contract and FastAPI foundation, Member 2's event bus, routing rules, and queue manager, and Member 3's consumers, SQLite persistence, replay, and monitoring APIs. Local mode runs without AWS credentials. Authentication adds Producer self-registration, Administrator-managed Consumer accounts, and role-scoped APIs.

## Local event flow

Member 1 creates and validates event envelopes. Member 2 publishes and routes events using `event_bus.event_bus.publish_event`. Member 3 consumes the designated Member 2 queues through `receive_event`, `acknowledge_event`, and `reject_event`; stores attempts and the original envelope in SQLite; and submits replay through the same event bus adapter.

The four consumer handlers are `OrderConsumer`, `DeliveryConsumer`, `NotificationConsumer`, and `CancellationConsumer`. Processing failures are retried up to three deliveries before the event is persisted to the local dead-letter table. Member 2's queue manager exposes read-only pending and in-flight counts for monitoring.

`POST /api/events` creates and validates events against the JSON Schema contracts under `contracts/`, then publishes through Member 2's shared event bus. Missing event IDs and timestamps are generated as UUID and UTC values. Validation success/failure outcomes are stored in SQLite and exposed by `GET /api/validation-logs`.

## Architecture

`backend/app.py` wires producer validation, the Member 3 API, and SQLite to Member 2's shared event bus, routing, and queues. `backend/integration/member2_adapters.py` is the local adapter boundary. `backend/auth/` contains password hashing, signed sessions, and role dependencies. `backend/database/models.py` defines repository records and `SQLiteRepository` implements event and user storage. `backend/aws/adapters.py` provides configurable Boto3 adapters for EventBridge, SQS, SNS, and a DynamoDB event archive mirror. AWS mode is opt-in; there are no AWS resources or credentials in this repository.

SQLite uses `data/event_mesh.db` by default. Boto3 is installed for opt-in AWS mode, but local mode does not initialize AWS clients or require credentials. The old Member 1 local adapter module remains part of the foundation but is not used by the integrated app.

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

Set `EVENT_MESH_AUTH_SECRET` to a stable random value, then set `EVENT_MESH_ADMIN_EMAIL` and `EVENT_MESH_ADMIN_PASSWORD` and run `python -m backend.auth.bootstrap` once to create the first Administrator. Public sign-up creates Producer accounts only. Administrators create Consumers at `/api/admin/users` and assign exactly one of the four registered consumers. Signed HttpOnly sessions protect the API. Set `EVENT_MESH_ENVIRONMENT` to label the local environment; keep `EVENT_MESH_ADAPTER_MODE=local` for local use. See [AWS_SETUP.md](AWS_SETUP.md) for AWS mode variables, resource setup, IAM permissions, and EC2 deployment instructions.

## Tests

Run the suite with `python -m pytest -q`. Tests cover Member 2 routing and queues, SQLite persistence, all four consumers, retry/DLQ behavior, shared-bus replay, role restrictions, and mocked AWS adapter behavior.
