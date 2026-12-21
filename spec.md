# Project Specification

# Contract-Driven Enterprise Event Mesh \& Content-Based Routing Layer

## 1\. Project Overview

### Problem Statement

Traditional point-to-point integrations create tight coupling between applications. When one application changes its event structure or business logic, other connected applications may also need changes. This creates fragile integrations, cascading failures, and difficulties in maintaining enterprise systems.

This project develops a **Contract-Driven Enterprise Event Mesh** that enables independent applications to communicate through standardized events.

The system will support:

* Versioned event contracts.
* JSON Schema-based event validation.
* Centralized event publishing.
* Content-based event routing.
* Independent event consumers.
* Retry handling and Dead Letter Queues (DLQ).
* Event processing logs and traceability.
* Event replay.
* Idempotent event processing.
* Loose coupling between producers and consumers.

### Project Goal

Build a working event-driven application locally using Python, then extend it using AWS services.

The project will demonstrate how multiple applications can communicate without directly depending on one another.

\---

## 2\. Technology Stack

### Local Development

|**Component**|**Technology**|
|-|-|
|Programming language|Python|
|Event format|JSON|
|Event validation|JSON Schema|
|Local database|SQLite|
|Queue simulation|Python queue abstraction|
|Testing|pytest|
|Version control|Git and GitHub|
|Development assistant|Codex|

### AWS Deployment

|**AWS Service**|**Responsibility**|
|-|-|
|Amazon EventBridge|Central event bus and content-based routing|
|Amazon SQS|Message queues|
|Amazon SQS DLQ|Failed message handling|
|Amazon DynamoDB|Event processing records and audit data|
|Amazon EC2|Host producer and consumer applications|
|AWS IAM|Secure service access and permissions|
|Amazon Route 53|DNS management, if required|

The local implementation must work without requiring an AWS account.

\---

## 3\. High-Level Architecture

### Event Flow

1. A producer creates an event.
2. The producer validates the event against its JSON Schema.
3. Invalid events are rejected before publishing.
4. Valid events are published to the event bus.
5. The event bus evaluates routing rules.
6. Matching events are delivered to the appropriate queues.
7. Consumers independently retrieve and process events.
8. Processing results are stored in SQLite.
9. Failed processing attempts are retried.
10. Events that exceed the retry limit are sent to the DLQ.
11. Previously stored events can be replayed.
12. Duplicate processing is prevented through idempotency checks.

### Architecture Diagram

```text
                 +----------------------+
                 |    Event Producer    |
                 +----------+-----------+
                            |
                            v
                 +----------------------+
                 | JSON Schema Validator|
                 +----------+-----------+
                            |
                  Valid Event Only
                            |
                            v
                 +----------------------+
                 |     Event Bus        |
                 +----------+-----------+
                            |
                            v
                 +----------------------+
                 | Content-Based Router |
                 +----------+-----------+
                            |
            +---------------+---------------+
            |               |               |
            v               v               v
      Order Queue      Delivery Queue  Notification Queue
            |               |               |
            v               v               v
      Order Consumer   Delivery Consumer Notification Consumer
            |               |               |
            +---------------+---------------+
                            |
                            v
                 +----------------------+
                 | Processing Database  |
                 |      SQLite          |
                 +----------------------+
                            |
                 +----------+-----------+
                 |                      |
                 v                      v
            Retry Handler          Event Replay
                 |
                 v
                DLQ
```

The diagram is a logical architecture. The implementation may use additional queues and consumers as required.

\---

## 4\. Common Event Contract

All team members must follow the same event structure.

### Standard Event Envelope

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

### Field Definitions

|**Field**|**Type**|**Description**|
|-|-|-|
|eventId|String|Unique identifier for the event|
|eventType|String|Name of the event|
|schemaVersion|String|Version of the event contract|
|timestamp|String|UTC timestamp in ISO 8601 format|
|source|String|Application that generated the event|
|detail|Object|Event-specific business information|

### Important Rules

* Every event must use the standard envelope.
* Every event must have a unique UUID as its eventId.
* Event types must use PascalCase.
* Timestamps must be UTC.
* Schema versions must be strings, such as `1.0` and `2.0`.
* Event payloads must be valid JSON.
* The original published event must not be modified during routing or processing.
* Processing metadata must be stored separately from the original event.

\---

## 5\. Event Types and Contracts

The project will initially support the following events.

|**Event Type**|**Purpose**|**Destination**|
|-|-|-|
|OrderCreated|A new order is created|order\_processing\_queue|
|PaymentCompleted|Payment succeeds|delivery\_queue|
|PaymentFailed|Payment fails|notification\_queue|
|OrderCancelled|An order is cancelled|cancellation\_queue|

### Schema Versioning

The project must support multiple versions of an event contract.

Example:

* OrderCreated v1.0
* OrderCreated v2.0

Each version must have a separate JSON Schema file.

Suggested location:

```text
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
```

### Compatibility Rules

* Adding an optional field can be backward compatible.
* Removing an existing required field is a breaking change.
* Changing a field's data type is a breaking change.
* Renaming an existing field is a breaking change.
* Making a previously optional field required can be a breaking change.

The schema registry must identify the correct schema using both eventType and schemaVersion.

\---

## 6\. Standard Application Response

All modules must use the following response format.

### Success Response

```json
{
  "success": true,
  "status": "SUCCESS",
  "message": "Event processed successfully",
  "eventId": "550e8400-e29b-41d4-a716-446655440000",
  "data": {},
  "error": null
}
```

### Failure Response

```json
{
  "success": false,
  "status": "FAILED",
  "message": "Event validation failed",
  "eventId": null,
  "data": null,
  "error": {
    "code": "SCHEMA\_VALIDATION\_ERROR",
    "details": "amount must be a number"
  }
}
```

### Response Rules

* success: Boolean.
* status: String.
* message: String.
* eventId: String or null.
* data: Object or null.
* error: Object or null.

Do not create different response formats in individual modules.

\---

## 7\. Routing Rules

The event bus must use content-based routing.

Initial routing configuration:

|**Condition**|**Destination Queue**|
|-|-|
|eventType = OrderCreated|order\_processing\_queue|
|eventType = PaymentCompleted|delivery\_queue|
|eventType = PaymentFailed|notification\_queue|
|eventType = OrderCancelled|cancellation\_queue|

The routing engine should be configurable and must not require changes to producer code when a new consumer is added.

### Routing Requirements

* Match events based on event content.
* Support eventType, source, schemaVersion, and detail fields.
* Support multiple matching rules where appropriate.
* Support fan-out when multiple rules match.
* Preserve the original event.
* Handle events that do not match any rule.
* Record routing failures.
* Do not silently discard events.

An unmatched event must be logged and handled through a clearly defined failure path.

\---

## 8\. Queue Management

The local implementation must provide a common queue abstraction.

Queue names:

```text
order\_processing\_queue
delivery\_queue
notification\_queue
cancellation\_queue
event\_failure\_dlq
```

### Required Queue Operations

```python
enqueue\_event(queue\_name, event)

receive\_event(queue\_name)

acknowledge\_event(queue\_name, receipt\_handle)

reject\_event(queue\_name, receipt\_handle, reason)
```

### Queue Message Contract

A successful receive operation must return a message object containing:

```python
{
    "receipt\_handle": "unique-message-receipt",
    "event": {
        # Original event envelope
    },
    "attempt\_count": 1
}
```

If no message is available, the receive operation returns `None`.

Consumers must acknowledge a message only after successful processing or after a terminal failure has been recorded.

The queue manager is owned by Member 2. Member 3 must use its public interface rather than implementing a separate queue system.

\---

## 9\. Consumer Processing

Consumers must operate independently of the producer.

Initial consumer responsibilities:

|**Consumer**|**Responsibility**|
|-|-|
|Order Consumer|Process OrderCreated|
|Delivery Consumer|Process PaymentCompleted|
|Notification Consumer|Process PaymentFailed|
|Cancellation Consumer|Process OrderCancelled|

### Consumer Requirements

* Retrieve events from the appropriate queue.
* Read the standard event envelope.
* Check whether the event has already been processed.
* Execute the relevant business logic.
* Store processing results.
* Acknowledge successful messages.
* Retry failed messages.
* Send exhausted failures to the DLQ.

Consumers must not directly call producer functions.

\---

## 10\. Retry and Dead Letter Queue

The local implementation must support a maximum of three processing attempts.

### Retry Flow

```text
Message Received
       |
       v
Consumer Processing
       |
   +---+---+
   |       |
Success  Failure
   |       |
   v       v
  ACK    Retry
           |
      Attempts < 3?
       /       \\
     Yes        No
      |          |
      v          v
   Retry       Send to DLQ
```

The retry limit must be configurable.

### DLQ Requirements

When processing fails after the retry limit, store:

* Original event.
* Event ID.
* Event type.
* Consumer name.
* Failure reason.
* Retry count.
* Failure timestamp.

The original event must remain available for inspection and recovery.

A DLQ is for failed delivery or processing. It is not the same as historical event archiving or event replay.

\---

## 11\. Database Design

The local implementation must use SQLite.

Suggested database location:

```text
data/event\_mesh.db
```

### Table 1: event\_processing\_logs

|**Column**|**Type**|**Description**|
|-|-|-|
|id|INTEGER PRIMARY KEY|Record identifier|
|event\_id|TEXT|Event identifier|
|event\_type|TEXT|Event type|
|schema\_version|TEXT|Schema version|
|consumer\_name|TEXT|Consumer name|
|processing\_status|TEXT|Current processing status|
|received\_at|TEXT|Received timestamp|
|completed\_at|TEXT|Completion timestamp|
|error\_message|TEXT|Failure information|
|replay\_count|INTEGER|Number of replay operations|

### Table 2: event\_archive

|**Column**|**Type**|**Description**|
|-|-|-|
|event\_id|TEXT PRIMARY KEY|Event identifier|
|event\_type|TEXT|Event type|
|schema\_version|TEXT|Schema version|
|original\_payload|TEXT|Original JSON event|
|source|TEXT|Event source|
|event\_timestamp|TEXT|Original event timestamp|
|archived\_at|TEXT|Archive timestamp|

### Table 3: processed\_events

|**Column**|**Type**|**Description**|
|-|-|-|
|event\_id|TEXT|Event identifier|
|consumer\_name|TEXT|Consumer name|
|processed\_at|TEXT|Processing timestamp|
|processing\_status|TEXT|Processing status|

Use a composite unique constraint on:

```text
(event\_id, consumer\_name)
```

This ensures that the same event is not processed repeatedly by the same consumer.

### Database Requirements

* Create tables automatically during application startup.
* Use parameterized SQL queries.
* Store timestamps in UTC ISO 8601 format.
* Do not store database files in Git.
* Keep database access in a shared database module.

\---

## 12\. Idempotency

The system must prevent duplicate business processing.

If a consumer receives an event that it has already successfully processed, it must not repeat the business operation.

The idempotency key is:

```text
event\_id + consumer\_name
```

Different consumers may process the same event independently.

For example, the same event can be processed by two different consumers, but neither consumer should execute its own business operation twice.

The idempotency check and business processing result should be coordinated safely. Avoid marking an event successful before its business operation has completed.

\---

## 13\. Event Replay

The project must demonstrate replay of previously stored events.

### Local Replay Flow

1. Identify the event using eventId.
2. Retrieve the original event from event\_archive.
3. Preserve its original eventId, eventType, schemaVersion, source, timestamp, and detail.
4. Record replay information.
5. Republish the original event through the local event bus.
6. Allow normal routing to deliver it to consumers.
7. Use idempotency to prevent duplicate business processing.

Replay must not directly invoke consumer functions.

The local implementation may republish the archived event through the bus. In AWS, use EventBridge Archive and Replay for historical event replay.

\---

## 14\. Processing Status Values

All modules must use these standard status values:

```text
RECEIVED
PROCESSING
SUCCESS
FAILED
RETRYING
DLQ
REPLAYED
```

Do not introduce alternative spellings for these statuses.

\---

## 15\. Shared Python Interfaces

All members must implement and use the agreed public interfaces.

### Producer and Validation — Member 1

```python
create\_event(event\_type, schema\_version, source, detail)

validate\_event(event)

publish\_event(event)
```

`publish\_event` must call the event bus interface. It must not implement routing itself.

### Event Bus and Routing — Member 2

```python
publish\_event(event)

route\_event(event)

enqueue\_event(queue\_name, event)

receive\_event(queue\_name)

acknowledge\_event(queue\_name, receipt\_handle)

reject\_event(queue\_name, receipt\_handle, reason)
```

### Consumers and Persistence — Member 3

```python
process\_event(event, consumer\_name)

record\_processing\_result(event, consumer\_name, status, error=None)

archive\_event(event)

replay\_event(event\_id)
```

### Interface Rules

* Keep function names and argument names consistent.
* Document return values and exceptions.
* Use the common response format for application-level results.
* Use a single shared set of constants and status values.
* Do not create duplicate implementations of shared interfaces.
* Do not change shared interfaces without agreement from all three members.

\---

## 16\. Team Responsibilities

### Member 1 — Producer and Event Contracts

Responsible for:

* Event creation.
* Standard event envelope.
* JSON Schema files.
* Schema versioning.
* Schema registry.
* Event validation.
* Rejecting malformed events.
* Publishing valid events through the shared event bus interface.

Suggested folders:

```text
producer/
contracts/
validation/
```

Member 1 must not implement routing or consumer processing.

### Member 2 — Event Bus, Routing, and Queues

Responsible for:

* Local event bus.
* Content-based routing.
* Routing rule configuration.
* Queue management.
* Message delivery.
* Queue acknowledgment interfaces.
* Unmatched-event handling.
* Routing tests.

Suggested folders:

```text
event\_bus/
routing/
queues/
```

Member 2 must not duplicate producer validation or consumer business logic.

### Member 3 — Consumers, Database, Retry, and Replay

Responsible for:

* Independent consumer handlers.
* SQLite database.
* Processing logs.
* Event archive.
* Idempotency.
* Retry handling.
* DLQ handling.
* Replay.
* Consumer and persistence tests.

Suggested folders:

```text
consumers/
database/
failure\_handling/
replay/
```

Member 3 must consume messages through Member 2's queue interface.

\---

## 17\. Recommended Repository Structure

```text
enterprise-event-mesh/
│
├── spec.md
├── CODEX\_PROMPT.md
├── README.md
├── requirements.txt
├── .gitignore
├── AGENTS.md
│
├── shared/
│   ├── \_\_init\_\_.py
│   ├── models.py
│   ├── interfaces.py
│   ├── constants.py
│   └── error\_codes.py
│
├── contracts/
│   ├── OrderCreated/
│   ├── PaymentCompleted/
│   ├── PaymentFailed/
│   └── OrderCancelled/
│
├── producer/
│   ├── producer.py
│   └── event\_factory.py
│
├── validation/
│   ├── validator.py
│   └── schema\_registry.py
│
├── event\_bus/
│   └── event\_bus.py
│
├── routing/
│   ├── router.py
│   └── routing\_rules.py
│
├── queues/
│   └── queue\_manager.py
│
├── consumers/
│   ├── order\_consumer.py
│   ├── delivery\_consumer.py
│   ├── notification\_consumer.py
│   └── cancellation\_consumer.py
│
├── database/
│   ├── db.py
│   ├── models.py
│   └── repository.py
│
├── failure\_handling/
│   ├── retry\_handler.py
│   └── dlq\_handler.py
│
├── replay/
│   └── replay\_manager.py
│
├── tests/
│   ├── unit/
│   └── integration/
│
└── data/
    └── .gitkeep
```

Members may add supporting files, but must not create competing versions of shared modules.

\---

## 18\. GitHub Branch Strategy

Use one GitHub repository with the following branches:

```text
main
  |
  +-- integration
         |
         +-- member-1
         |
         +-- member-2
         |
         +-- member-3
```

### Branch Responsibilities

|**Branch**|**Purpose**|
|-|-|
|main|Stable final project|
|integration|Combined development and integration|
|member-1|Producer and validation|
|member-2|Event bus and routing|
|member-3|Consumers and persistence|

### Workflow

1. Create the repository and `main` branch.
2. Create `integration` from `main`.
3. Add shared interfaces, constants, models, and this specification to `integration`.
4. Merge and stabilize the shared foundation.
5. Create all three member branches from the updated `integration`.
6. Each member works only on their assigned branch.
7. Members create pull requests into `integration`.
8. Review and test each pull request.
9. Run end-to-end integration tests after all modules are merged.
10. Merge `integration` into `main` only after successful testing.

Never create member branches from different versions of the shared interfaces.

Do not directly push unfinished work into `main`.

\---

## 19\. Testing Requirements

The project must include unit tests and end-to-end integration tests.

### Producer and Validation Tests

* Valid OrderCreated event is accepted.
* Invalid JSON event is rejected.
* Missing required field is rejected.
* Unsupported event type is rejected.
* Unsupported schema version is rejected.
* Incorrect field type is rejected.
* Valid event is published.

### Routing Tests

* OrderCreated reaches the order queue.
* PaymentCompleted reaches the delivery queue.
* PaymentFailed reaches the notification queue.
* OrderCancelled reaches the cancellation queue.
* Multiple matching rules support fan-out.
* Unmatched events are handled safely.
* Original event content remains unchanged.

### Consumer Tests

* Each consumer processes its correct event.
* Successful processing is recorded.
* Duplicate processing is prevented.
* Failed processing is retried.
* Exhausted retries are sent to the DLQ.
* Processing logs are recorded correctly.

### Replay Tests

* Archived event can be retrieved.
* Replay preserves the original event ID.
* Replay uses the event bus.
* Replay does not directly invoke a consumer.
* Duplicate replay does not repeat successful business processing.

### End-to-End Test

Demonstrate the complete flow:

```text
Create Order
     |
     v
Validate Event
     |
     v
Publish Event
     |
     v
Route Event
     |
     v
Order Queue
     |
     v
Order Consumer
     |
     v
Save Processing Result
```

Also demonstrate at least one invalid event, one processing failure leading to DLQ, and one replay.

\---

## 20\. AWS Deployment Plan

AWS deployment will happen only after the local implementation is stable.

### AWS Architecture Mapping

|**Local Component**|**AWS Implementation**|
|-|-|
|Local event bus|EventBridge custom event bus|
|Local routing engine|EventBridge rules|
|Local queues|Amazon SQS|
|Local DLQ|Amazon SQS DLQ|
|SQLite processing database|DynamoDB|
|Local applications|EC2|
|Local replay|EventBridge Archive and Replay|
|Local permissions|IAM roles and policies|
|Local DNS, if needed|Route 53|

### AWS Requirements

* Use a custom EventBridge event bus.
* Configure EventBridge rules for content-based routing.
* Use SQS queues as rule targets.
* Configure appropriate retry policies and DLQs.
* Store processing and idempotency records in DynamoDB.
* Deploy producer and consumer applications on EC2.
* Use IAM roles instead of hardcoded AWS credentials.
* Use Route 53 only if a DNS name is required.
* Do not expose AWS credentials in source code or GitHub.

### Important Technical Note

JSON Schema validation must be performed by the producer or an application-side validation layer before publishing. EventBridge routing rules are not a replacement for full application-level JSON Schema validation.

SQS DLQs and EventBridge Archive/Replay serve different purposes:

* SQS DLQ: stores messages that could not be successfully processed or delivered according to configured retry behavior.
* EventBridge Archive/Replay: supports retaining and replaying historical events.

DynamoDB records are created only when the application explicitly writes them.

\---

## 21\. Definition of Done

The local project is considered complete when:

* All four event types are supported.
* At least two versions of OrderCreated are supported.
* JSON Schema validation works.
* Invalid events are rejected before publishing.
* Content-based routing works.
* All four consumers operate independently.
* Processing results are stored in SQLite.
* Retry and DLQ functionality work.
* Idempotency is demonstrated.
* Event archive and replay work.
* Unit tests pass.
* End-to-end integration tests pass.
* All three members' modules work together.
* README contains setup and execution instructions.
* No secrets or local database files are committed.

The AWS phase begins after these requirements are met.

\---

## 22\. Final Project Outcome

The final demonstration should prove that:

1. Producers do not need to know which consumers exist.
2. Event contracts provide a standard communication format.
3. Schema versions support controlled changes.
4. Routing is based on event content.
5. Consumers are independent.
6. Malformed events are safely rejected.
7. Failures are retried and eventually isolated in a DLQ.
8. Events can be traced through processing logs.
9. Historical events can be replayed.
10. Duplicate processing is prevented.

The completed project should demonstrate a loosely coupled, contract-driven, reliable event-driven architecture suitable for enterprise integration scenarios.

## **2.** `CODEX\_PROMPT.md`

Create another file named **`CODEX\_PROMPT.md`** in the root of the same repository.

This is the master instruction for Codex. It tells Codex how to build the project while respecting the three-member division and shared interfaces.

