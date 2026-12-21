# Member 2 Integration Guide

This guide describes the current local Python implementation owned by Member 2: event bus publishing, content-based routing, and in-memory queue operations. It does not define producer validation, consumer processing, persistence, retry policy, DLQ processing, or replay.

## Project structure

```text
event_bus/
    __init__.py
    event_bus.py          # publish_event(event)
routing/
    __init__.py
    router.py             # route_event(event), result and failure handling
    routing_rules.py      # configurable matching rules
queues/
    __init__.py
    constants.py          # Member 2 queue-name constants
    queue_manager.py      # in-memory enqueue/receive/ack/reject operations
tests/
    unit/
    integration/
```

Queues are in memory and are local to the running Python process. The implementation does not use AWS services.

## Member 1: publish a validated event

Member 1 should create and validate the standard event envelope, then publish the valid event through the bus:

```python
from event_bus.event_bus import publish_event

result = publish_event(event)
```

`publish_event(event)` takes one event dictionary and returns the routing result. It assumes validation has already happened; it does not create events or perform JSON Schema validation. It calls `route_event(event)`.

Routing success returns the common application result shape with `success=True`, `status="SUCCESS"`, and `data.destinations`. An unmatched event or routing error returns `success=False` and includes an error code and details. Callers should inspect the result before deciding whether to retry publishing.

## Routing rules

Each rule has `conditions` and one `destination`. Every condition must match for that rule to match. Condition keys use dotted paths to access nested dictionary values. For example, `detail.order.region` reads `event["detail"]["order"]["region"]`.

Default rules:

| Condition | Destination |
|---|---|
| `eventType == "OrderCreated"` | `order_processing_queue` |
| `eventType == "PaymentCompleted"` | `delivery_queue` |
| `eventType == "PaymentFailed"` | `notification_queue` |
| `eventType == "OrderCancelled"` | `cancellation_queue` |

Rules can match `eventType`, `source`, `schemaVersion`, and any available nested `detail` field. If several rules match, the router sends a separate deep copy of the event to each destination (fan-out). Rule order determines the order of attempted deliveries.

## Configure and reset routing rules

The active rules can be replaced at runtime without changing producer code:

```python
from routing.routing_rules import configure_routing_rules, reset_routing_rules

configure_routing_rules([
    {
        "conditions": {"eventType": "OrderCreated", "detail.priority": "high"},
        "destination": "priority_orders_queue",
    },
    {
        "conditions": {"source": "billing-service", "schemaVersion": "2.0"},
        "destination": "billing_v2_queue",
    },
])

# Restore the four defaults:
reset_routing_rules()
```

`configure_routing_rules(rules)` accepts a list or tuple of rule dictionaries. It validates the documented rule structure: each rule must have a non-empty `conditions` dictionary and non-empty string `destination`, and condition paths must be non-empty dotted strings. It raises `ValueError` for these validation failures. This does not imply every possible invalid input or copying failure is converted into `ValueError`. An empty list is allowed and makes every event unmatched. The configuration is process-local.

`get_routing_rules()` returns a defensive copy of the active rules. `matching_destinations(event, rules=None)` returns all matching destination names; when `rules` is omitted, it uses the active configured rules.

## Queue names

The queue constants are in `queues.constants`:

```text
order_processing_queue
delivery_queue
notification_queue
cancellation_queue
event_failure_dlq
```

The queue manager also permits a non-empty custom queue name, which creates an in-memory queue on first use. Empty or non-string names raise `ValueError`.

## Member 3: consume and settle queue messages

Member 3 should use the queue manager’s public functions rather than creating another queue implementation:

```python
from queues.queue_manager import (
    receive_event,
    acknowledge_event,
    reject_event,
)

message = receive_event("order_processing_queue")
if message is not None:
    event = message["event"]
    receipt = message["receipt_handle"]
    # Process the event and persist the result in Member 3's modules.
    acknowledge_event("order_processing_queue", receipt)
```

Function contracts:

| Function | Parameters | Return value | Exceptions / behavior |
|---|---|---|---|
| `enqueue_event(queue_name, event)` | Queue name string; event dictionary | Unique receipt-handle string | `ValueError` for the documented validation errors: invalid queue name or non-dictionary event. Exceptions from `deepcopy(event)`, if any, may also propagate. |
| `receive_event(queue_name)` | Queue name string | `None`, or `{"receipt_handle": str, "event": dict, "attempt_count": int}` | `ValueError` for invalid queue name |
| `acknowledge_event(queue_name, receipt_handle)` | Queue name and receipt string | `True` after removing in-flight tracking | `ValueError` when the handle is unknown or belongs to another queue |
| `reject_event(queue_name, receipt_handle, reason)` | Queue name, receipt string, reason | `True` after returning the message to its queue | `ValueError` when the handle is unknown or belongs to another queue |

`enqueue_event` stores a deep copy. `receive_event` returns a deep copy, so mutation by the producer or consumer does not mutate the queue’s stored event. Every newly enqueued message starts with `attempt_count == 1`.

### Receipt handles

Each enqueue creates a UUID string receipt handle. A successful receive moves that message to in-flight tracking. Acknowledge or reject must use the same queue name and the receipt handle from that receive. An unknown handle, a handle used with the wrong queue, or a handle already settled through acknowledge/reject raises `ValueError`. Acknowledge removes in-flight tracking. Reject removes the message from in-flight tracking, increments its attempt count, and puts it back at the end of the same queue.

The `reason` argument to `reject_event` is currently discarded by the queue manager. Member 3 remains responsible for recording processing failures and their reasons. The queue manager does not impose a retry limit or move rejected messages to the DLQ.

## Unmatched events and routing failures

If no rule matches, the router logs a warning and attempts to enqueue an unchanged copy of the event to `event_failure_dlq`. It returns a failed result with code `UNMATCHED_EVENT`; when the enqueue succeeds, `data.destinations` contains the failure queue name.

If a matching destination enqueue raises an exception, the router logs the failure, continues attempting other matched destinations, then attempts to enqueue an unchanged event copy to `event_failure_dlq`. The result reports successful destinations under `data.destinations`, failed destinations with their reasons under `data.failed_destinations`, and whether failure-queue recording succeeded under `data.failure_recorded`. If failure-queue enqueue also fails, `data.failure_queue_error` describes that error.

If rule evaluation fails because of malformed active rules, the router logs it and attempts the same failure-queue recording. Invalid rules passed to `configure_routing_rules` are rejected with `ValueError` before replacing the active configuration.

## Partial fan-out and duplicates

Fan-out delivery is performed one destination at a time. A destination can receive an event successfully even if another destination fails later. In that case, `publish_event` returns a failed result that lists both successful and failed destinations, and the original event is additionally attempted in the failure queue.

Do not assume that a failed overall publish means no consumer received the event. If the publisher blindly retries the full event, already successful destinations can receive duplicates. The current Member 2 implementation does not deduplicate publishes or provide per-destination retry tracking. Coordinate retry and idempotency behavior with Member 1 and Member 3.

## Event flow

```text
Member 1 creates and validates event
                 |
                 v
        publish_event(event)
                 |
                 v
    Evaluate active routing rules
          /             \
     no match          matches
        |          one or more queues
        v                 |
 event_failure_dlq        v
                  enqueue copied event(s)
                         |
                Member 3 receives message
                         |
                acknowledge or reject
```

## Complete minimal example

```python
from event_bus.event_bus import publish_event
from queues.constants import ORDER_PROCESSING_QUEUE
from queues.queue_manager import acknowledge_event, receive_event
from routing.routing_rules import configure_routing_rules, reset_routing_rules

event = {
    "eventId": "550e8400-e29b-41d4-a716-446655440000",
    "eventType": "OrderCreated",
    "schemaVersion": "1.0",
    "timestamp": "2026-12-21T10:00:00Z",
    "source": "order-service",
    "detail": {"orderId": "ORD501", "priority": "high"},
}

configure_routing_rules([
    {"conditions": {"eventType": "OrderCreated", "detail.priority": "high"},
     "destination": ORDER_PROCESSING_QUEUE},
])
result = publish_event(event)
if result["success"]:
    message = receive_event(ORDER_PROCESSING_QUEUE)
    if message is not None:
        # Replace this comment with Member 3's consumer and persistence call.
        acknowledge_event(ORDER_PROCESSING_QUEUE, message["receipt_handle"])

reset_routing_rules()
```

## Items requiring team agreement

- **Member 1:** Decide how producer code should react to partial fan-out failure. Successful destinations may already have queued the event, so a whole-event retry can duplicate delivery.
- **Member 3:** Agree who reads and records routing failures placed in `event_failure_dlq`; this guide describes only enqueueing those events, not DLQ processing.
- **Member 3:** Agree how rejection reason recording is connected to consumer processing records. `reject_event` currently discards `reason` and only requeues/increments `attempt_count`.
- **Member 3:** Confirm that the queue’s immediate requeue behavior is compatible with the consumer retry policy and configured maximum attempts. Member 2 does not enforce retry limits.
- **All members:** Confirm the queue function return values and exceptions suit the shared integration contract. The queue functions currently return a receipt string or boolean and raise `ValueError`; they do not return the common application response dictionary.

