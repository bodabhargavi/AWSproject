# PROJECT SPECIFICATION

# Contract-Driven Enterprise Event Mesh & Content-Based Routing Layer

## 1. Project Overview

### Domain
Domain 02 — Serverless Computing & Event-Driven Engineering

### Project Title
Contract-Driven Enterprise Event Mesh & Content-Based Routing Layer

### Objective

Build a locally hosted web application that demonstrates a contract-driven enterprise event mesh.

The system must allow independent producers to publish business events, validate incoming events against versioned JSON schemas, route events based on their attributes, and deliver them to independent consumer handlers.

The application must also support failure handling, retries, Dead Letter Queue (DLQ), event archiving, replay, idempotency, and end-to-end processing traceability.

The initial implementation must run entirely on the local machine. Its architecture must be designed so that AWS services can be integrated later without rewriting the core application.

## 2. Problem Statement

Point-to-point integrations across autonomous engineering teams create brittle coupling. An isolated schema change in one system can cause failures in multiple connected systems.

A decoupled event-driven architecture solves this problem by allowing producers to publish events independently of downstream consumers.

The event bus validates and routes events to appropriate consumers based on event types and attributes.

The system must ensure:

- Producers do not directly depend on consumers.
- Events follow versioned contracts.
- Invalid events are rejected safely.
- Routing is based on event content.
- Consumers process events independently.
- Failed events can be retried and isolated.
- Processing outcomes are traceable.
- Archived events can be replayed.

## 3. Implementation Scope

### Phase 1 — Localhost implementation

The entire application must work locally without requiring AWS credentials or AWS infrastructure.

The user must be able to open the application in a browser.

Example:

http://localhost:8000

The local implementation will use:

- Python for backend processing.
- FastAPI for REST APIs.
- HTML, CSS, and JavaScript for the frontend.
- JSON Schema for event validation.
- A local Python event bus.
- A local queue manager.
- SQLite for persistence.
- pytest for automated testing.

### Phase 2 — Future AWS integration

The architecture must support future integration with:

- Amazon EventBridge
- Amazon SQS
- Amazon SNS
- Amazon DynamoDB
- AWS IAM
- Amazon EC2, if required for hosting

Do not implement or require AWS connectivity in Phase 1.

Do not create fake AWS connections. Local services must be clearly identified as local implementations.

## 4. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python 3.11+ and FastAPI |
| API server | Uvicorn |
| Event contracts | JSON Schema |
| Schema validation | jsonschema |
| Local event bus | Python |
| Local queues | Python queue abstraction |
| Database | SQLite |
| Database access | Python sqlite3 |
| Logging | Python logging |
| Testing | pytest |
| AWS integration readiness | Service interfaces and adapters |

Use a clean and modular architecture.

Avoid unnecessary frameworks and dependencies.

## 5. Functional Requirements

### 5.1 Event Producer

The application must allow users to create and publish business events through the website.

The backend must expose:

- create_event()
- validate_event()
- publish_event()

Every event must contain:

- eventId
- eventType
- schemaVersion
- timestamp
- source
- detail

Example:

{
  "eventId": "550e8400-e29b-41d4-a716-446655440000",
  "eventType": "OrderCreated",
  "schemaVersion": "1.0",
  "timestamp": "2026-12-21T10:00:00Z",
  "source": "order-service",
  "detail": {
    "orderId": "ORD501",
    "customerId": "CUS101",
    "amount": 2500,
    "currency": "INR"
  }
}

Requirements:

- Generate UUID event IDs.
- Generate UTC timestamps.
- Preserve the original event payload.
- Validate events before publishing.
- Reject unsupported event types and versions.
- Producers must not contain routing or consumer business logic.

### 5.2 Versioned Event Contracts

Store JSON schemas in separate files under the contracts directory.

Initial event contracts:

| Event type | Supported versions |
|---|---|
| OrderCreated | 1.0, 2.0 |
| PaymentCompleted | 1.0 |
| PaymentFailed | 1.0 |
| OrderCancelled | 1.0 |

Example structure:

contracts/
    OrderCreated/
        v1.0.json
        v2.0.json
    PaymentCompleted/
        v1.0.json
    PaymentFailed/
        v1.0.json
    OrderCancelled/
        v1.0.json

The schema registry must identify the correct schema using eventType and schemaVersion.

Compatibility requirements:

Backward-compatible changes may include adding optional fields.

Breaking changes include:

- Removing required fields.
- Changing an existing field's data type.
- Renaming existing fields.
- Making an optional field mandatory.
- Removing fields required by existing consumers.

The system must not silently accept unsupported schema versions.

### 5.3 Event Validation

Validate every incoming event against its registered schema.

The system must check:

- Required fields.
- Data types.
- Event type.
- Schema version.
- Timestamp format.
- Event envelope structure.
- Event-specific detail structure.

Invalid events must be rejected before routing.

The website must show clear validation results and rejection reasons.

Malformed events must not enter normal consumer queues.

Record validation failures for traceability.

### 5.4 Event Bus

Implement a local event bus with the following interface:

publish_event(event)

Responsibilities:

- Receive validated events.
- Pass events to the routing engine.
- Coordinate event publication.
- Preserve event identity and original payload.
- Record publication outcomes.
- Handle routing errors safely.

The event bus must not contain consumer-specific business logic.

### 5.5 Content-Based Routing

Implement configurable routing rules.

The routing engine must support matching on:

- eventType
- schemaVersion
- source
- detail attributes

Initial routing configuration:

| Event type | Destination queue |
|---|---|
| OrderCreated | order_processing_queue |
| PaymentCompleted | delivery_queue |
| PaymentFailed | notification_queue |
| OrderCancelled | cancellation_queue |

Requirements:

- Support multiple routing rules.
- Support multiple destinations for a matching event.
- Support fan-out.
- Allow rules to be maintained separately from event bus code.
- Handle unmatched events safely.
- Record routing decisions.
- Never silently discard events.

### 5.6 Local Queue Manager

Implement a queue abstraction with the following queues:

- order_processing_queue
- delivery_queue
- notification_queue
- cancellation_queue
- event_failure_dlq

Required interfaces:

enqueue_event(queue_name, event)

receive_event(queue_name)

acknowledge_event(queue_name, receipt_handle)

reject_event(queue_name, receipt_handle, reason)

The receive operation must return the event, receipt handle, and attempt count.

Consumers must retrieve events through the queue manager.

Queue messages must be acknowledged only after successful processing or safe terminal failure recording.

Keep queue operations independent of consumer implementations.

### 5.7 Independent Consumers

Create four independent consumers.

1. Order Consumer
   - Handles OrderCreated.
   - Simulates order processing.

2. Delivery Consumer
   - Handles PaymentCompleted.
   - Simulates delivery initiation.

3. Notification Consumer
   - Handles PaymentFailed.
   - Simulates sending a payment failure notification.

4. Cancellation Consumer
   - Handles OrderCancelled.
   - Simulates order cancellation.

Requirements:

- Each consumer must have independent processing logic.
- Consumers must not directly communicate with one another.
- Consumers must not call producers.
- Consumers must retrieve events through the queue manager.
- Consumers must persist processing outcomes.
- Consumers must acknowledge successfully processed events.
- Consumers must support retries and DLQ handling.
- Consumers must return standardized processing responses.

Business operations may be simulated because the project focuses on event processing rather than implementing a complete shopping application.

### 5.8 Standard Processing Response

Success response:

{
  "success": true,
  "status": "SUCCESS",
  "message": "Event processed successfully",
  "eventId": "event-id",
  "data": {},
  "error": null
}

Failure response:

{
  "success": false,
  "status": "FAILED",
  "message": "Event processing failed",
  "eventId": "event-id",
  "data": null,
  "error": {
    "code": "PROCESSING_ERROR",
    "details": "Description of error"
  }
}

### 5.9 Event Status Management

Support the following statuses:

- RECEIVED
- VALIDATION_FAILED
- VALIDATED
- ROUTED
- PROCESSING
- SUCCESS
- FAILED
- RETRYING
- DLQ
- REPLAYED

Record relevant status transitions with timestamps.

### 5.10 Retry Mechanism

Implement configurable retry handling.

Default maximum attempts: 3.

Requirements:

- Record each failed attempt.
- Track attempt counts.
- Record failure reasons.
- Retry failed processing.
- Do not retry forever.
- Move events to DLQ after maximum attempts.
- Preserve the original event payload.

### 5.11 Dead Letter Queue

Implement a separate event_failure_dlq.

It must store:

- Event ID.
- Original event payload.
- Consumer name.
- Failure reason.
- Attempt count.
- Failure timestamp.

The website must allow users to inspect failed events.

DLQ records must remain separate from archived successful events.

### 5.12 Event Archive

Archive every accepted event before or as part of its publication workflow.

Store:

- Event ID.
- Event type.
- Schema version.
- Original JSON payload.
- Source.
- Event timestamp.
- Archive timestamp.

The archived payload must remain unchanged.

### 5.13 Event Replay

Implement:

replay_event(event_id)

Requirements:

- Retrieve the original event from the archive.
- Preserve its original event ID.
- Preserve its event type and schema version.
- Preserve its original timestamp and source.
- Record replay information.
- Publish it through the event bus again.
- Apply normal validation and routing.
- Do not directly call consumers.
- Apply idempotency checks to prevent repeating successful processing.

The website must provide a replay action for archived events and eligible failed events.

### 5.14 Idempotency

Use the logical key:

(event_id, consumer_name)

Requirements:

- Prevent the same consumer from successfully processing the same event more than once.
- Allow different consumers to process the same event independently.
- Use database constraints to prevent duplicate records.
- Do not mark an event as successfully processed before its business operation succeeds.
- Handle duplicate delivery safely.

### 5.15 Processing Logs and Traceability

Use Python logging and persistent SQLite processing records.

Capture:

- Event creation.
- Schema validation.
- Publication.
- Routing.
- Queue delivery.
- Consumer processing.
- Processing success.
- Processing failure.
- Retry attempts.
- DLQ movement.
- Archiving.
- Replay.

Include eventId in logs wherever possible.

Avoid logging sensitive payload data.

## 6. Database Requirements

Use SQLite.

Database location:

data/event_mesh.db

Initialize the database automatically on application startup.

Create the following tables.

### event_processing_logs

Fields:

- id
- event_id
- event_type
- schema_version
- consumer_name
- processing_status
- received_at
- completed_at
- error_message
- replay_count

### event_archive

Fields:

- event_id (primary key)
- event_type
- schema_version
- original_payload
- source
- event_timestamp
- archived_at

### processed_events

Fields:

- event_id
- consumer_name
- processed_at
- processing_status

Create a composite unique constraint on:

(event_id, consumer_name)

### dead_letter_events

Fields:

- id
- event_id
- consumer_name
- original_payload
- failure_reason
- attempt_count
- failed_at

### event_replay_logs

Fields:

- id
- event_id
- replayed_at
- replay_status
- replay_reason

Use parameterized SQL queries and proper transactions.

Keep database operations in a separate repository/database layer.

## 7. Website Requirements

The project must have a functional browser-based frontend.

The frontend must communicate with the Python backend through REST APIs.

Design the website as a clean, modern enterprise monitoring dashboard.

It should be responsive and easy to navigate.

### 7.1 Dashboard

Display:

- Total events.
- Successfully processed events.
- Failed events.
- Events currently being processed.
- DLQ event count.
- Recent event activity.

All displayed statistics must come from actual backend/database data.

Do not hardcode dashboard values.

### 7.2 Publish Event Page

Provide:

- Event type selector.
- Schema version selector.
- Source field.
- JSON payload editor.
- Publish button.
- Validation result.
- Publication result.

Allow users to view the generated event ID.

### 7.3 Event Routing Page

Show:

- Event ID.
- Event type.
- Matched routing rule.
- Destination queue.
- Routing status.
- Routing timestamp.

Provide a visual flow showing:

Producer → Validation → Event Bus → Router → Queue → Consumer.

### 7.4 Queue Monitoring Page

Display the available queues:

- Order Processing Queue.
- Delivery Queue.
- Notification Queue.
- Cancellation Queue.
- Event Failure DLQ.

For each queue, show:

- Queue name.
- Pending event count.
- Processed count where applicable.
- Recent messages.
- Queue processing status.

### 7.5 Consumer Monitoring Page

Display four independent consumers.

For each consumer show:

- Consumer name.
- Associated queue.
- Events processed.
- Successful events.
- Failed events.
- Recent processing activity.

Provide an action to process pending events.

### 7.6 Event Logs Page

Display event history in a searchable table.

Include:

- Event ID.
- Event type.
- Schema version.
- Source.
- Processing status.
- Consumer.
- Timestamp.

Allow filtering by event type, status, consumer, and date where practical.

Provide an event details view showing the original payload and processing history.

### 7.7 DLQ and Replay Page

Display failed events with:

- Event ID.
- Consumer name.
- Failure reason.
- Attempt count.
- Failed timestamp.

Provide a replay action where appropriate.

Display replay history and results.

### 7.8 User Experience

Requirements:

- Clear navigation.
- Consistent styling.
- Responsive layout.
- Loading indicators.
- Success and failure messages.
- Empty states.
- Error handling.
- Confirmation before replaying an event.
- No fake activity or placeholder statistics presented as real results.

Use a professional enterprise dashboard design.

## 8. Backend REST API Requirements

Implement REST APIs using FastAPI.

Suggested endpoints:

### Events

POST /api/events

Create, validate, and publish an event.

GET /api/events

List events.

GET /api/events/{event_id}

Get event details.

GET /api/events/{event_id}/history

Get processing history.

### Queues

GET /api/queues

List queues and queue statistics.

GET /api/queues/{queue_name}

Get queue information.

POST /api/queues/{queue_name}/process

Process pending messages in a queue.

### Consumers

GET /api/consumers

List consumers and statistics.

POST /api/consumers/process-all

Process pending messages across all consumers.

### Routing

GET /api/routing/rules

Get routing rules.

### DLQ

GET /api/dlq

List failed events.

GET /api/dlq/{event_id}

Get DLQ event details.

### Archive and Replay

GET /api/archive

List archived events.

GET /api/archive/{event_id}

Get archived event details.

POST /api/replay/{event_id}

Replay an archived event.

### Dashboard

GET /api/dashboard/stats

Return actual dashboard statistics.

### Health

GET /api/health

Return application health.

Use appropriate HTTP status codes and consistent JSON response formats.

Add input validation and error handling.

## 9. AWS Integration Readiness

The application must use a service abstraction and adapter architecture.

Separate business logic from infrastructure-specific implementations.

Create interfaces for:

- Event bus.
- Queue service.
- Notification service.
- Event repository.
- Permission/authorization service.

Create local implementations first.

Suggested future AWS adapters:

| Interface | Local implementation | Future AWS implementation |
|---|---|---|
| Event bus | LocalEventBus | EventBridgeAdapter |
| Queue service | LocalQueueManager | SQSAdapter |
| Notification service | LocalNotificationService | SNSAdapter |
| Event repository | SQLiteRepository | DynamoDBRepository |
| Permission service | LocalPermissionService | IAM-based authorization |

Use dependency injection or configuration to select implementations.

Requirements:

- The frontend must not depend on whether the backend uses local or AWS services.
- Business logic must not import AWS SDK code directly.
- AWS-specific code must be isolated in a separate infrastructure layer.
- The local application must continue working without AWS credentials.
- Do not claim AWS services are connected when they are not.

Include a configuration mechanism to select the local implementation by default.

Do not install or configure AWS services in this phase.

## 10. Loose-Coupling Verification

Implement tests demonstrating that producers and consumers are independent.

At minimum demonstrate:

1. Publishing an event does not require a consumer to be directly available.
2. A new consumer can subscribe to a routing rule without modifying the producer.
3. Changing consumer processing logic does not require changes to event creation.
4. An unsupported schema version is rejected without affecting other consumers.
5. Multiple consumers can independently process the same event where routing rules allow fan-out.

## 11. Project Folder Structure

Use a modular folder structure similar to:

enterprise-event-mesh/
│
├── spec.md
├── README.md
├── requirements.txt
├── .gitignore
├── main.py
│
├── frontend/
│   ├── index.html
│   ├── pages/
│   ├── css/
│   ├── js/
│   └── assets/
│
├── backend/
│   ├── __init__.py
│   ├── app.py
│   ├── api/
│   │   ├── events.py
│   │   ├── queues.py
│   │   ├── consumers.py
│   │   ├── routing.py
│   │   ├── archive.py
│   │   ├── dlq.py
│   │   └── dashboard.py
│   │
│   ├── shared/
│   ├── producer/
│   ├── validation/
│   ├── event_bus/
│   ├── routing/
│   ├── queues/
│   ├── consumers/
│   ├── failure_handling/
│   ├── replay/
│   └── services/
│
├── infrastructure/
│   ├── interfaces/
│   ├── local/
│   │   ├── local_event_bus.py
│   │   ├── local_queue.py
│   │   ├── local_notification.py
│   │   └── sqlite_repository.py
│   └── aws/
│       └── README.md
│
├── contracts/
│   ├── OrderCreated/
│   ├── PaymentCompleted/
│   ├── PaymentFailed/
│   └── OrderCancelled/
│
├── database/
│   ├── db.py
│   ├── models.py
│   └── repository.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── api/
│
├── data/
│   └── .gitkeep
│
└── logs/
    └── .gitkeep

Codex may adjust the exact structure if there is a clear architectural reason. Maintain separation of concerns.

## 12. Testing Requirements

Use pytest.

Create unit, integration, and API tests.

### Event creation

- Event ID generation.
- Timestamp generation.
- Event envelope validation.
- Required fields.

### Schema validation

- Valid event.
- Invalid event.
- Missing fields.
- Invalid data types.
- Unsupported event types.
- Unsupported schema versions.

### Routing

- All four event types.
- Multiple routing rules.
- Fan-out.
- Unmatched events.
- Attribute-based routing.

### Queue manager

- Enqueue.
- Receive.
- Empty queue.
- Acknowledge.
- Reject.
- Attempt tracking.

### Consumers

- Successful processing.
- Failure handling.
- Duplicate event prevention.
- Independent processing.
- Persistence of results.

### Retry and DLQ

- Retry after failure.
- Maximum retry attempts.
- DLQ movement.
- Failure reason persistence.

### Archive and replay

- Event archiving.
- Payload preservation.
- Original event ID preservation.
- Replay through event bus.
- Duplicate replay protection.

### Website and APIs

- Publish event endpoint.
- Invalid event rejection.
- Dashboard statistics.
- Queue statistics.
- Consumer processing.
- Event history.
- DLQ retrieval.
- Replay endpoint.

### End-to-end integration

Test the complete workflow:

Producer → Validation → Event Bus → Router → Queue → Consumer → SQLite.

Test that the complete workflow works locally.

## 13. Logging and Error Handling

Use Python logging.

Support:

- DEBUG
- INFO
- WARNING
- ERROR
- CRITICAL

Record event IDs in log messages.

Use structured and meaningful error responses.

Do not expose internal stack traces to frontend users.

Log detailed errors on the backend for debugging.

## 14. Application Execution

The application must be simple to run.

Installation:

python -m venv venv

Windows:

venv\Scripts\activate

Install dependencies:

pip install -r requirements.txt

Start application:

uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000

Open browser:

http://localhost:8000

The application must automatically:

- Initialize SQLite.
- Load event schemas.
- Initialize local service adapters.
- Register routing rules.
- Register consumers.
- Initialize required queues.
- Serve the frontend.

Include a health endpoint.

The project must run without any AWS credentials.

## 15. README Requirements

Create a complete README explaining:

1. Project overview.
2. Problem statement.
3. Project objectives.
4. Architecture.
5. Technology stack.
6. Project folder structure.
7. Installation.
8. Running the localhost application.
9. Publishing events.
10. Event contract versions.
11. Event validation.
12. Routing.
13. Queue processing.
14. Consumer processing.
15. Retry and DLQ.
16. Archive and replay.
17. Running tests.
18. AWS integration readiness.
19. Current limitations.

Include example event payloads and screenshots only if they are actually generated from the running application.

## 16. Development Instructions for Codex

Follow these instructions carefully.

### General rules

- Read this entire specification before implementation.
- Inspect the existing repository before creating or modifying files.
- Build a functional application, not just a static UI.
- Implement actual backend functionality for all dashboard actions.
- Do not hardcode event statistics.
- Do not use mock data as if it were real backend data.
- Do not implement AWS connectivity in the initial phase.
- Keep all local services functional.
- Keep business logic independent of infrastructure adapters.
- Do not put all application logic into one Python file.
- Use clear naming, comments, and modular code.
- Do not implement unnecessary features outside the scope.
- Do not claim tests pass unless they have actually been executed.

### Implement in phases

Phase 1: Project foundation and architecture.

- Inspect repository.
- Create folder structure.
- Set up requirements.
- Create shared models and constants.
- Define service interfaces.
- Configure FastAPI.
- Create initial frontend layout.

Phase 2: Event contracts and validation.

- Create JSON schemas.
- Implement schema registry.
- Implement event creation.
- Implement event validation.
- Add validation tests.

Phase 3: Event bus and routing.

- Implement local event bus.
- Implement configurable routing.
- Support multiple matching rules.
- Support fan-out.
- Add routing tests.

Phase 4: Queue manager.

- Implement local queues.
- Implement queue interfaces.
- Implement acknowledgment and rejection.
- Add queue tests.

Phase 5: Consumers.

- Implement four independent consumers.
- Implement standardized responses.
- Implement business processing simulations.
- Add consumer tests.

Phase 6: Database and persistence.

- Implement SQLite.
- Create required tables.
- Implement repositories.
- Add persistence and idempotency tests.

Phase 7: Retry and DLQ.

- Implement retry handling.
- Implement attempt tracking.
- Implement DLQ.
- Add failure-handling tests.

Phase 8: Archive and replay.

- Implement archive.
- Implement replay.
- Preserve original event data.
- Add replay and idempotency tests.

Phase 9: REST APIs and frontend integration.

- Implement all required endpoints.
- Connect the frontend to the backend.
- Implement real dashboard statistics.
- Implement publishing, routing, queue, consumer, log, DLQ and replay screens.
- Test all website actions.

Phase 10: Final testing and documentation.

- Run all tests.
- Fix failures.
- Verify the application starts.
- Verify all website functionality.
- Complete README.
- Report remaining limitations.

Do not blindly implement all phases in a single step. Work phase by phase and maintain a working application.

## 17. Final Acceptance Criteria

The project is considered complete when:

1. The website opens successfully on localhost.
2. Users can publish business events from the browser.
3. Events are validated against versioned JSON schemas.
4. Invalid events are safely rejected.
5. Valid events are routed based on their attributes.
6. Events reach the correct local queues.
7. Independent consumers process events.
8. Processing results are stored in SQLite.
9. Duplicate processing is prevented.
10. Failed events are retried.
11. Events move to DLQ after maximum attempts.
12. Events are archived.
13. Archived events can be replayed.
14. Dashboard statistics reflect actual backend data.
15. Event history and processing outcomes are visible.
16. REST APIs work correctly.
17. Automated tests pass.
18. The project runs without AWS credentials.
19. Local service implementations are separated from future AWS adapters.
20. The application is ready for a future AWS integration phase without requiring a major architectural rewrite.

## 18. Expected Final Deliverable

The final output must be a fully functional, locally hosted Enterprise Event Mesh web application.

It must include:

- Browser-based frontend.
- Python FastAPI backend.
- Versioned event contracts.
- Event validation.
- Local event bus.
- Content-based routing.
- Local queues.
- Independent consumers.
- SQLite persistence.
- Retry and DLQ.
- Event archive and replay.
- Processing logs.
- REST APIs.
- Automated tests.
- README documentation.
- AWS-ready service abstraction architecture.

The final application must demonstrate the complete event lifecycle through an interactive website.

**Priority: Build a working localhost application first. AWS connectivity will be added in a later phase with mentor guidance.**
