# Contract-Driven Enterprise Event Mesh

A FastAPI application for validating, routing, consuming, and monitoring versioned business events. It combines a local event-processing foundation with role-based dashboards and configurable AWS adapters.

> **Project status:** Local mode runs with SQLite and does not need AWS credentials. AWS adapters are configurable, but AWS resources must be created and configured separately. This repository does not create AWS resources or claim that a production AWS deployment is complete.

## What the application does

- Accepts business events through the Producer API and validates them against versioned JSON Schema contracts in `contracts/`.
- Routes valid events through the shared event bus and content-based routing implementation.
- Provides four consumer handlers: Order, Delivery, Notification, and Cancellation.
- Records event archives, processing attempts, validation outcomes, idempotency state, replay history, and dead-letter records in SQLite in local mode.
- Retries failed processing up to three deliveries before recording the event in the local dead-letter queue.
- Replays archived events through the shared event bus.
- Provides Producer, Consumer, and Administrator access with backend-enforced role permissions.

## Roles

| Role | Access |
| --- | --- |
| Producer | Publicly registers, creates and publishes events, and views relevant event results. |
| Consumer | Is created by an Administrator and can access only the assigned consumer queue and its events. |
| Administrator | Manages users and monitors consumers, queues, events, and system activity. |

## Architecture

```mermaid
flowchart LR
    UI[Web dashboard] --> API[FastAPI]
    API --> Auth[Authentication and RBAC]
    API --> Producer[Producer and schema validation]
    Producer --> Bus[Shared event bus and routing]
    Bus --> Queues[Consumer queues]
    Queues --> Consumers[Four consumer handlers]
    API --> SQLite[(SQLite repository)]
    Consumers --> SQLite
    Replay[Replay API] --> Bus
    API -. optional AWS mode .-> EB[EventBridge]
    EB --> SQS[SQS queues]
    Consumers -. AWS queue adapter .-> SQS
    SQLite -. archive mirror .-> DDB[(DynamoDB event archive)]
    Consumers -. optional notification .-> SNS[SNS]
```

The local integration uses the existing shared event bus, routing engine, and queue manager. In AWS mode, EventBridge handles AWS routing and the configured adapters connect to SQS, SNS, and DynamoDB. The application does not provision these resources.

### Data storage

- **Local mode:** SQLite at `data/event_mesh.db` stores application users and event-processing data.
- **AWS mode:** SQLite remains the source for users and operational processing records. The current DynamoDB adapter mirrors archived event envelopes to one configured table with a string partition key named `eventId`; it does not migrate all SQLite records to DynamoDB.

## Requirements

- Python 3.11 or newer
- Git (to clone the repository)

## Run locally

From the project root, create a virtual environment and install dependencies.

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:EVENT_MESH_ENVIRONMENT = "local"
$env:EVENT_MESH_ADAPTER_MODE = "local"
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
```

### macOS or Linux

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export EVENT_MESH_ENVIRONMENT=local
export EVENT_MESH_ADAPTER_MODE=local
python -m uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
```

Open <http://localhost:8000> for the dashboard. The health endpoint is <http://localhost:8000/api/health>, and interactive API documentation is <http://localhost:8000/docs>.

Public registration creates Producer accounts. For the first Administrator, configure `EVENT_MESH_ADMIN_EMAIL`, `EVENT_MESH_ADMIN_PASSWORD` (at least 12 characters), and a private `EVENT_MESH_AUTH_SECRET`, then run:

```bash
python -m backend.auth.bootstrap
```

The bootstrap command creates an Administrator in the configured SQLite database if that email does not already exist. Administrators can then create Consumer accounts and assign each one queue access. Keep the authentication secret stable; changing it invalidates existing signed sessions.

## API overview

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | Reports application and adapter mode. |
| `POST /api/auth/register` | Registers a Producer account. |
| `POST /api/auth/login` / `POST /api/auth/logout` | Starts or ends an application session. |
| `GET /api/auth/me` | Returns the signed-in account and role. |
| `POST /api/events` | Validates and publishes an event. |
| `/api/admin/users` | Administrator-only user and Consumer assignment management. |
| `/api/consumers`, `/api/processing-logs`, `/api/archive`, `/api/dlq`, `/api/replay` | Consumer processing and event traceability operations (role restrictions apply). |

See <http://localhost:8000/docs> for the complete request and response schemas.

## Optional AWS mode

AWS mode uses Boto3 and the normal AWS credential provider chain. On EC2, use an instance role with least-privilege permissions; do not place access keys in source code or frontend files. Configure the required environment values only after the resources exist:

- `EVENT_MESH_ADAPTER_MODE=aws`
- `EVENT_MESH_ENVIRONMENT=aws`
- `AWS_REGION` (for example, `ap-south-1`)
- `EVENT_MESH_EVENT_BUS_NAME`
- `EVENT_MESH_SQS_QUEUE_URLS` (JSON mapping for all four consumer queues)
- `EVENT_MESH_DYNAMODB_TABLE`
- `EVENT_MESH_SNS_TOPIC_ARN`
- `EVENT_MESH_AUTH_SECRET` (private, stable, and at least 32 characters outside local development)

EventBridge’s default bus can be used by setting its name to `default`; a custom bus is not required. EventBridge rules and targets are still needed to route published events to SQS. The application does not create buses, rules, queues, topics, tables, or IAM policies automatically. Configure these values in the server environment, never in committed files. See [AWS_SETUP.md](AWS_SETUP.md) for resource, IAM, and EC2 instructions.

## Tests

Run the automated suite from the project root:

```bash
python -m pytest -q
```

AWS adapter tests use mocks and do not contact AWS. A successful local test run does not verify credentials, permissions, or live AWS resources.

## Repository layout

```text
backend/api/             FastAPI endpoints for auth, events, consumers, and monitoring
backend/auth/            Password hashing, signed sessions, and role checks
backend/aws/             Configurable Boto3 adapters
backend/consumers/       Four consumer handlers
backend/database/        SQLite database and repository layer
backend/integration/     Adapter boundary to the shared local event bus and queues
backend/producer/        Event creation and publication
backend/replay/          Event replay service
backend/validation/      Versioned event contract validation
contracts/               JSON Schema event contracts
frontend/                Browser dashboard
 event_bus/, routing/, queues/  Shared event bus, content routing, and queue manager
tests/                   Automated tests
AWS_SETUP.md             AWS configuration and EC2 deployment guide
```

## Security notes

- Never commit `.env` files, passwords, session secrets, AWS credentials, or local database files.
- Keep public registration restricted to Producer accounts; Consumer creation is Administrator-only.
- Use HTTPS for public deployments. Do not expose a development server or submit real passwords over plain HTTP.
- Restrict EC2 security-group access and use an IAM instance role for AWS service access.
