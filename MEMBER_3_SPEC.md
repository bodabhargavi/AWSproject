# Member 3 – Consumers, Database & Replay
## Project: Contract-Driven Enterprise Event Mesh & Content-Based Routing Layer

## 1. Role and Responsibility

Member 3 is responsible for developing the consumer layer, event processing database, event traceability, failure handling, and replay functionality.

The implementation must integrate with the components developed by:

- **Member 1:** Producer, versioned event contracts, schema validation.
- **Member 2:** Event dispatcher, content-based routing, and consumer queues.
- **Member 3:** Independent consumers, database persistence, processing logs, failed-event management, and replay.

Member 3 must not independently recreate the producer, schema validation, event dispatcher, or routing engine.

The initial implementation must run locally without AWS credentials. AWS integration will be introduced later.

---

## 2. Technology Stack

Use the following technologies:

- Python 3.11+
- FastAPI for backend API integration
- SQLite for local database storage
- SQLAlchemy or Python's SQLite interface for database operations
- Pydantic for data validation where appropriate
- HTML, CSS, and JavaScript for frontend integration
- Pytest for testing

The architecture must allow SQLite to be replaced by Amazon DynamoDB later.

---

## 3. Main Objectives

Implement the following functionality:

1. Develop independent consumer handlers.
2. Receive events from queues created by Member 2.
3. Process events according to their event types.
4. Store event processing records in the database.
5. Maintain complete event processing history.
6. Handle consumer processing failures.
7. Store failed events for inspection.
8. Implement event replay.
9. Prevent duplicate processing through idempotency.
10. Provide APIs for monitoring consumers, event history, failed events, and replay.

---

## 4. Consumer Architecture

Develop four independent consumers.

### 4.1 Order Consumer

Consumer name: `OrderConsumer`

Queue: `order_processing_queue`

Responsibilities:
- Process `OrderCreated` events.
- Extract order details from the event.
- Record successful processing.
- Store processing status and timestamps.

### 4.2 Delivery Consumer

Consumer name: `DeliveryConsumer`

Queue: `delivery_queue`

Responsibilities:
- Process `PaymentCompleted` events.
- Extract payment and order information.
- Simulate initiating a delivery workflow.
- Record successful processing.

### 4.3 Notification Consumer

Consumer name: `NotificationConsumer`

Queue: `notification_queue`

Responsibilities:
- Process `PaymentFailed` events.
- Extract relevant payment information.
- Simulate generating a customer notification.
- Record successful processing.

### 4.4 Cancellation Consumer

Consumer name: `CancellationConsumer`

Queue: `cancellation_queue`

Responsibilities:
- Process `OrderCancelled` events.
- Extract cancellation information.
- Simulate updating cancellation status.
- Record successful processing.

### Consumer Independence

Each consumer must:

- Have its own processing logic.
- Process only events delivered to its designated queue.
- Avoid directly calling another consumer.
- Avoid depending on the producer's internal implementation.
- Receive events using the common event structure.
- Handle its own processing errors.
- Record its processing outcome.

Consumers must not directly publish events or implement routing logic.

---

## 5. Shared Event Structure

All consumers must accept the common event envelope established by Member 1 and Member 2.

Example:

```json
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
```

Important requirements:

- Preserve the original event ID.
- Preserve the original event type.
- Preserve the schema version.
- Preserve the original timestamp.
- Preserve the complete event payload.
- Do not independently change the event structure.

If the event structure changes through team integration, update the consumer implementation to remain compatible with the agreed shared contract.

---

## 6. Database Implementation

Use SQLite for the local implementation.

Database location:

`data/event_mesh.db`

Create the following tables.

### 6.1 event_processing_logs

Stores every consumer processing attempt.

Fields:

| Field | Description |
|---|---|
| id | Primary key |
| event_id | Original event ID |
| event_type | Type of event |
| consumer_name | Consumer that processed the event |
| queue_name | Source queue |
| status | Processing status |
| attempt_number | Processing attempt |
| received_at | Time received |
| processed_at | Time processing completed |
| error_message | Error details, if any |

### 6.2 event_archive

Stores the original event payload for traceability and replay.

Fields:

| Field | Description |
|---|---|
| id | Primary key |
| event_id | Original event ID |
| event_type | Event type |
| schema_version | Schema version |
| source | Event source |
| original_timestamp | Original event timestamp |
| payload | Complete original JSON event |
| archived_at | Archive timestamp |

The original payload must not be modified during archiving.

Avoid creating duplicate archive entries for the same event ID.

### 6.3 processed_events

Tracks successfully processed events and prevents duplicate processing.

Fields:

| Field | Description |
|---|---|
| id | Primary key |
| event_id | Original event ID |
| consumer_name | Consumer name |
| processed_at | Successful processing time |
| status | Processing status |

Add a unique constraint on:

`(event_id, consumer_name)`

This ensures that the same consumer does not process the same event more than once after successful completion.

Different consumers must still be allowed to process the same event if the architecture permits it.

### 6.4 dead_letter_events

Stores events that could not be processed successfully.

Fields:

| Field | Description |
|---|---|
| id | Primary key |
| event_id | Original event ID |
| event_type | Event type |
| consumer_name | Consumer that failed |
| payload | Original event payload |
| error_message | Failure reason |
| retry_count | Number of attempts |
| failed_at | Failure timestamp |
| status | DLQ status |

### 6.5 event_replay_logs

Tracks every replay operation.

Fields:

| Field | Description |
|---|---|
| id | Primary key |
| event_id | Original event ID |
| replayed_by | Replay requester or system |
| replayed_at | Replay timestamp |
| replay_status | Replay outcome |
| message | Additional information |

---

## 7. Event Processing Workflow

Implement the following workflow:

1. Member 2 routes an event to a consumer queue.
2. Member 3's consumer receives the event.
3. The consumer checks whether the event has already been successfully processed by that consumer.
4. If already processed, skip duplicate execution.
5. If not processed, begin processing.
6. Record a processing attempt in `event_processing_logs`.
7. Execute the consumer's business logic.
8. On success:
   - Mark the processing attempt as `SUCCESS`.
   - Store the event in `processed_events`.
   - Ensure the original event is available in `event_archive`.
9. On failure:
   - Record the error.
   - Update the attempt status to `FAILED`.
   - Allow retry handling.
10. If the maximum retry count is exceeded, store the event in `dead_letter_events`.

Use a default maximum of three processing attempts.

The processing logic must not mark an event as successfully processed before its business logic has completed.

Use database transactions where appropriate to keep processing records consistent.

---

## 8. Failure Handling

Implement failure handling independently for each consumer.

Required behavior:

- Catch processing exceptions.
- Record the error message.
- Record the failed processing attempt.
- Maintain the retry count.
- Retry processing up to the configured maximum.
- Move events that exceed the retry limit into the dead-letter queue.
- Preserve the original event payload.
- Prevent one consumer's failure from crashing the complete event mesh.

The local implementation can simulate consumer failures for testing.

Provide a controlled way to trigger a processing failure in the development environment. Do not make normal production processing depend on random failures.

---

## 9. Event Replay

Implement replay functionality for events stored in the archive or dead-letter queue.

### Replay Workflow

1. User selects a failed event from the website.
2. User clicks the Replay action.
3. Backend retrieves the original event payload.
4. Backend submits the event through the shared event bus interface used by Member 2.
5. Member 2's routing logic routes the event again.
6. The appropriate consumer receives and processes it.
7. The replay operation is recorded in `event_replay_logs`.
8. The processing result is available through the event history.

### Replay Rules

- Preserve the original event ID.
- Preserve the original event type.
- Preserve the original schema version.
- Preserve the original timestamp.
- Preserve the original source.
- Do not modify the original payload.
- Do not directly call consumer handlers from the replay API.
- Replay must use the normal event bus and routing pipeline.
- Record every replay attempt.
- Prevent duplicate successful processing through idempotency.

Replay should not bypass the producer's and routing layer's agreed event validation and routing requirements. Reuse the existing pipeline rather than implementing a separate one.

---

## 10. Backend API Requirements

Create the following API endpoints for Member 3.

### Consumer APIs

**GET `/api/consumers`**

Returns the list of available consumers and their current status.

**GET `/api/consumers/{consumer_name}`**

Returns information about an individual consumer.

**POST `/api/consumers/{consumer_name}/process`**

Processes available events from the selected consumer's queue using the queue interface provided by Member 2.

**POST `/api/consumers/process-all`**

Processes available events across all consumer queues.

### Event Traceability APIs

**GET `/api/processing-logs`**

Returns consumer processing records.

Support optional filters:
- event_id
- event_type
- consumer_name
- status

**GET `/api/events/{event_id}/history`**

Returns the complete processing history of an event, including attempts, failures, and replay operations.

**GET `/api/archive**

Returns archived events.

**GET `/api/archive/{event_id}`**

Returns the original archived event and its details.

### Dead-Letter Queue APIs

**GET `/api/dlq`**

Returns failed events.

**GET `/api/dlq/{event_id}`**

Returns details of a particular failed event.

### Replay APIs

**POST `/api/replay/{event_id}`**

Replays an archived or failed event through the shared event bus interface.

**GET `/api/replay/logs**

Returns replay history.

### Dashboard Integration APIs

**GET `/api/consumers/stats**

Returns:
- Total events processed
- Successful processing count
- Failed processing count
- Events awaiting processing, if available from the queue interface
- Consumer-wise processing statistics

Use actual database and queue data. Do not hardcode dashboard statistics.

---

## 11. API Response Standards

Use consistent JSON responses.

Successful response:

```json
{
  "success": true,
  "message": "Event processed successfully",
  "data": {
    "eventId": "550e8400-e29b-41d4-a716-446655440000",
    "consumer": "OrderConsumer",
    "status": "SUCCESS"
  }
}
```

Failure response:

```json
{
  "success": false,
  "message": "Event processing failed",
  "error": {
    "eventId": "550e8400-e29b-41d4-a716-446655440000",
    "reason": "Consumer processing error"
  }
}
```

Use appropriate HTTP status codes.

Do not expose sensitive internal stack traces through public API responses.

---

## 12. Frontend Requirements

Member 3's backend must integrate with the shared website.

The following sections should be available.

### Consumer Monitoring

Display:
- Consumer name
- Connected queue
- Consumer status
- Total processed events
- Successful events
- Failed events

### Event Processing Logs

Display:
- Event ID
- Event type
- Consumer
- Processing status
- Attempt number
- Processing timestamp
- Error message, if applicable

Provide filters for event type, consumer, and status.

### Event Archive

Display:
- Event ID
- Event type
- Schema version
- Source
- Archived timestamp

Allow users to inspect the original payload.

### Dead-Letter Queue

Display:
- Event ID
- Event type
- Failed consumer
- Retry count
- Failure reason
- Failed timestamp
- Current status

Provide a Replay button for eligible events.

### Replay History

Display:
- Event ID
- Replay timestamp
- Replay status
- Replay message

All displayed information must come from backend APIs.

Do not create hardcoded statistics or pretend that AWS monitoring is connected.

---

## 13. Integration Contracts with Other Members

This section is important. Member 3 must integrate with the existing implementation instead of creating duplicate components.

### Member 1 Integration

Member 1 provides:
- Event envelope structure
- Event type definitions
- Schema versions
- Validated event payloads

Member 3 must consume the same event structure and preserve the original payload.

Member 3 must not implement a second producer or independent schema system.

### Member 2 Integration

Member 2 provides:
- Event dispatcher
- Event bus interface
- Routing engine
- Consumer queue management
- Queue-based event delivery

Member 3 must use the shared queue interface to receive events.

Member 3 must use the shared event bus interface to replay events.

Do not implement another event dispatcher or routing engine.

### Required Shared Interfaces

Coordinate the exact method names with Members 1 and 2 before integration.

The expected logical interfaces are:

```python
class Consumer:
    def process_event(self, event: dict):
        pass
```

```python
class QueueService:
    def receive_messages(self, queue_name: str):
        pass

    def acknowledge_message(self, message_id: str):
        pass
```

```python
class EventBus:
    def publish(self, event: dict):
        pass
```

These are logical interface examples, not instructions to create duplicate implementations if the other members already provide them.

Member 3 must adapt to the agreed interfaces.

---

## 14. Suggested Folder Structure

Create Member 3's code using the following logical structure. If the shared repository already has equivalent folders, reuse them instead of creating duplicate structures.

```text
backend/
├── consumers/
│   ├── __init__.py
│   ├── base_consumer.py
│   ├── order_consumer.py
│   ├── delivery_consumer.py
│   ├── notification_consumer.py
│   └── cancellation_consumer.py
│
├── database/
│   ├── __init__.py
│   ├── db.py
│   ├── models.py
│   └── repository.py
│
├── monitoring/
│   ├── __init__.py
│   ├── processing_logs.py
│   └── consumer_stats.py
│
├── failure_handling/
│   ├── __init__.py
│   ├── retry_manager.py
│   └── dead_letter_queue.py
│
├── replay/
│   ├── __init__.py
│   └── replay_service.py
│
└── api/
    ├── consumers.py
    ├── processing_logs.py
    ├── archive.py
    ├── dlq.py
    └── replay.py

data/
└── event_mesh.db

tests/
├── unit/
│   ├── test_consumers.py
│   ├── test_database.py
│   ├── test_retry.py
│   └── test_replay.py
│
├── integration/
│   └── test_consumer_pipeline.py
│
└── api/
    └── test_consumer_apis.py
```

---

## 15. AWS Integration Preparation

The first version must work locally.

Prepare the code so that local storage can later be replaced by AWS services.

| Local implementation | Future AWS integration |
|---|---|
| SQLiteRepository | DynamoDBRepository |
| Local processing logs | CloudWatch Logs |
| Local consumer monitoring | CloudWatch metrics |
| Local dead-letter storage | SQS DLQ |
| Local replay service | AWS event bus and queue-based replay workflow |

Use repository and service interfaces so the consumer business logic does not depend directly on SQLite.

Do not connect to AWS or require AWS credentials in the initial implementation.

Do not claim that CloudWatch or DynamoDB is active until the actual AWS integration is configured.

---

## 16. Testing Requirements

Write tests for the following cases.

### Consumer Tests

- OrderCreated is processed by OrderConsumer.
- PaymentCompleted is processed by DeliveryConsumer.
- PaymentFailed is processed by NotificationConsumer.
- OrderCancelled is processed by CancellationConsumer.
- Consumers process only events delivered to their queues.

### Database Tests

- Processing records are stored correctly.
- Original event payloads are archived.
- Processing statuses are updated.
- Duplicate successful processing is prevented.
- Different consumers can process the same event independently.

### Failure Tests

- Consumer exceptions are recorded.
- Retry count increases correctly.
- Events are moved to the DLQ after the configured maximum attempts.
- One consumer's failure does not crash other consumers.

### Replay Tests

- Archived events can be replayed.
- Failed events can be replayed.
- Original event information is preserved.
- Replay goes through the shared event bus.
- Replay operations are logged.
- Duplicate processing is prevented.

### API Tests

Test all Member 3 API endpoints and their expected response structures.

---

## 17. Acceptance Criteria

Member 3's implementation is considered complete when:

1. Four independent consumer handlers are implemented.
2. Consumers can receive events from Member 2's queues.
3. Each consumer processes its designated event types.
4. Successful processing is recorded in SQLite.
5. Original events are preserved in the archive.
6. Processing attempts and failures are traceable.
7. Retry handling works correctly.
8. Failed events are stored in the DLQ.
9. Archived and failed events can be replayed.
10. Replay uses the shared event bus rather than directly invoking a consumer.
11. Idempotency prevents duplicate successful processing.
12. APIs return real database-backed information.
13. Frontend monitoring sections can consume the APIs.
14. All relevant tests pass.
15. The implementation runs locally without AWS credentials.
16. The implementation is ready for future DynamoDB and AWS monitoring integration.

---

## 18. Development Instructions for Codex

Before writing code:

1. Inspect the existing repository.
2. Read the root project specification.
3. Identify existing shared event structures and interfaces.
4. Identify the APIs and modules developed by Members 1 and 2.
5. Reuse existing interfaces instead of creating duplicates.
6. Keep Member 3's implementation modular.

Development order:

**Phase 1 – Database**
- Configure SQLite.
- Create database models and tables.
- Implement repository operations.
- Test persistence.

**Phase 2 – Consumers**
- Implement the base consumer.
- Implement all four independent consumers.
- Connect consumers to the queue interface.
- Test individual consumer behavior.

**Phase 3 – Processing and Failure Handling**
- Implement processing logs.
- Implement idempotency.
- Implement retry handling.
- Implement dead-letter storage.

**Phase 4 – Replay**
- Implement archive retrieval.
- Implement replay service.
- Connect replay to the shared event bus.
- Record replay history.

**Phase 5 – APIs and Frontend Integration**
- Implement consumer APIs.
- Implement processing history APIs.
- Implement archive and DLQ APIs.
- Implement replay APIs.
- Connect monitoring sections to real backend data.

**Phase 6 – Testing and Integration**
- Run unit tests.
- Run integration tests.
- Test with Member 1's event payloads.
- Test with Member 2's routing and queue implementation.
- Fix integration issues.

### Important Instructions

- Do not rewrite the entire project.
- Do not modify Member 1's producer or schema validation modules unnecessarily.
- Do not rewrite Member 2's dispatcher or routing engine.
- Do not create a separate event bus or queue system.
- Do not hardcode dashboard statistics.
- Do not directly invoke consumer handlers during replay.
- Do not add AWS dependencies to the local execution path.
- Maintain consistent naming, API response structures, and event formats across all three members.

**Final goal:** Deliver a modular consumer, database, monitoring, failure-handling, and replay subsystem that integrates cleanly with the producer and routing modules to form one working enterprise event mesh.
