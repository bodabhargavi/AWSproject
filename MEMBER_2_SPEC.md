# Member 2 Specification

## Contract-Driven Enterprise Event Mesh \& Content-Based Routing Layer

**Role:** Member 2 — Event Bus, Routing, and Queue Management

**Implementation phase:** Local Python implementation first. AWS implementation is a later phase, after local integration is stable.

This document is a Member 2 work extract prepared from the supplied common `spec.md` and `CODEX\_PROMPT.md`. It is not a separately supplied original document.

\---

## 1\. Responsibilities

Member 2 owns these modules:

* Local Event Bus
* Content-Based Routing
* Queue Management
* Routing and queue tests

Member 2 must not implement:

* Producer event creation or JSON Schema validation (Member 1).
* Consumer business logic, database persistence, retry, DLQ, or replay (Member 3).

Do not create duplicate shared interfaces or a competing queue system.

## 2\. Routing rules

Implement these initial content-based routing rules:

|Event condition|Destination queue|
|-|-|
|`eventType = OrderCreated`|`order\_processing\_queue`|
|`eventType = PaymentCompleted`|`delivery\_queue`|
|`eventType = PaymentFailed`|`notification\_queue`|
|`eventType = OrderCancelled`|`cancellation\_queue`|

The router must be configurable and support matching on:

* `eventType`
* `source`
* `schemaVersion`
* fields inside `detail`

It must support multiple matching rules (fan-out), preserve the original event, handle unmatched events and routing failures, and never silently discard an event.

## 3\. Queue names

Use these exact queue names:

* `order\_processing\_queue`
* `delivery\_queue`
* `notification\_queue`
* `cancellation\_queue`
* `event\_failure\_dlq`

The failure DLQ is part of the overall project failure-handling design. Coordinate its integration with Member 3; do not independently implement Member 3's retry/DLQ processing responsibilities.

## 4\. Required shared functions

Implement the queue operations using the agreed shared interfaces:

```python
enqueue\_event(queue\_name, event)
receive\_event(queue\_name)
acknowledge\_event(queue\_name, receipt\_handle)
reject\_event(queue\_name, receipt\_handle, reason)
```

The common interface section also specifies:

```python
publish\_event(event)
route\_event(event)
```

`publish\_event(event)` passes a valid event to the event bus. It must not contain producer-side validation or routing logic. `route\_event(event)` evaluates the configured routing rules and sends the event to matching queues.

`receive\_event(queue\_name)` must return `None` when no message is available. When a message is available, its result follows this contract:

```python
{
    "receipt\_handle": "unique-message-receipt",
    "event": { /\* original event \*/ },
    "attempt\_count": 1
}
```

Acknowledge only after the receiving consumer has successfully processed the event or has recorded a terminal failure, according to the shared project contract. Reject must use the agreed queue interface and failure-handling integration.

## 5\. Required module structure

Use the common repository structure:

```text
event\_bus/
    \_\_init\_\_.py
    event\_bus.py

routing/
    \_\_init\_\_.py
    router.py
    routing\_rules.py

queues/
    \_\_init\_\_.py
    queue\_manager.py
```

Add tests in the shared test structure:

```text
tests/
    unit/
    integration/
```

Do not create competing versions of shared modules.

## 6\. Testing requirements

Add and run tests that verify:

* Each of the four event types reaches its correct queue.
* Multiple matching rules and fan-out work.
* Unmatched events are logged and handled through the agreed failure path.
* Routing failures are not silently discarded.
* The original event is not modified during routing.
* Queue enqueue and receive operations work.
* Acknowledge and reject operations work according to the agreed interface.
* The queue message contract and empty-queue `None` behavior are respected.

Use `pytest`. Run the relevant tests and report actual results; do not claim tests passed unless they were executed successfully.

## 7\. Integration requirements

* Follow the common event envelope, response format, queue names, status values, and shared interfaces in `spec.md`.
* Member 1 publishes valid events through the shared `publish\_event(event)` interface.
* Member 3 uses Member 2's queue interface to receive events.
* Coordinate interface questions with the other members before changing shared function names, arguments, or return formats.
* Preserve the original event payload throughout routing and delivery.

## 8\. Local-first and AWS-later rule

Build and test the local Python implementation first. Do not add AWS dependencies or implement EventBridge/SQS in this phase. AWS mapping and deployment are addressed by the common specification after the local system is stable.

## 9\. Codex working instructions

Before editing:

1. Read the common `spec.md`, common `CODEX\_PROMPT.md`, and this Member 2 specification.
2. Inspect the existing repository and shared modules.
3. Identify interface mismatches and missing dependencies.
4. Present an implementation plan and the files it intends to create or modify.

Then implement only Member 2's assigned modules, add tests, run them, and report:

* Files created or modified.
* Functionality implemented.
* Tests executed and actual results.
* Remaining issues or interface questions.

Do not modify other members' modules unnecessarily. Do not change agreed shared interfaces without approval. Do not switch branches, commit, push, or merge automatically unless explicitly instructed.

