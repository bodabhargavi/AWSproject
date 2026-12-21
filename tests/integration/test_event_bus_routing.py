import pytest

from event_bus.event_bus import publish_event
from queues.constants import CANCELLATION_QUEUE, DELIVERY_QUEUE, NOTIFICATION_QUEUE, ORDER_PROCESSING_QUEUE
from queues.constants import EVENT_FAILURE_DLQ
from queues.queue_manager import acknowledge_event, enqueue_event, receive_event
from routing import router
from routing.routing_rules import configure_routing_rules, reset_routing_rules


@pytest.fixture(autouse=True)
def isolate_state():
    from queues import queue_manager
    with queue_manager._lock:
        queue_manager._queues.clear()
        queue_manager._in_flight.clear()
        queue_manager._queues.update({name: queue_manager.deque() for name in queue_manager.QUEUE_NAMES})
    reset_routing_rules()
    yield
    reset_routing_rules()


def test_publish_routes_order_created_end_to_end():
    event = {"eventId": "integration-1", "eventType": "OrderCreated", "schemaVersion": "1.0",
             "timestamp": "2026-12-21T00:00:00Z", "source": "test", "detail": {"orderId": "o1"}}
    result = publish_event(event)
    message = receive_event(ORDER_PROCESSING_QUEUE)
    assert result["success"] is True
    assert message["event"] == event
    assert message["event"] is not event


@pytest.mark.parametrize("kind,queue_name", [
    ("OrderCreated", ORDER_PROCESSING_QUEUE),
    ("PaymentCompleted", DELIVERY_QUEUE),
    ("PaymentFailed", NOTIFICATION_QUEUE),
    ("OrderCancelled", CANCELLATION_QUEUE),
])
def test_all_initial_event_types_deliver_to_their_queue(kind, queue_name):
    event = {"eventId": f"integration-{kind}", "eventType": kind, "schemaVersion": "1.0",
             "timestamp": "2026-12-21T00:00:00Z", "source": "test", "detail": {}}
    assert publish_event(event)["success"] is True
    message = receive_event(queue_name)
    assert message is not None and message["event"] == event
    acknowledge_event(queue_name, message["receipt_handle"])


def test_unmatched_publish_routes_to_failure_queue():
    event = {"eventId": "integration-unknown", "eventType": "Unknown", "source": "test", "detail": {}}
    result = publish_event(event)
    message = receive_event("event_failure_dlq")
    assert result["success"] is False
    assert message["event"] == event


def test_partial_fanout_failure_preserves_original_in_failure_queue(monkeypatch):
    configure_routing_rules([
        {"conditions": {"eventType": "OrderCreated"}, "destination": "integration_good"},
        {"conditions": {"eventType": "OrderCreated"}, "destination": "integration_bad"},
    ])
    original = {"eventId": "integration-partial", "eventType": "OrderCreated", "schemaVersion": "1.0",
                "timestamp": "2026-12-21T00:00:00Z", "source": "test", "detail": {"nested": {"value": 1}}}
    delivered = []

    def enqueue_with_one_failure(queue_name, payload):
        if queue_name == "integration_bad":
            raise RuntimeError("destination unavailable")
        if queue_name == "integration_good":
            delivered.append(queue_name)
        return enqueue_event(queue_name, payload)

    monkeypatch.setattr(router, "enqueue_event", enqueue_with_one_failure)
    result = publish_event(original)

    good_message = receive_event("integration_good")
    failure_message = receive_event(EVENT_FAILURE_DLQ)
    assert delivered == ["integration_good"]
    assert good_message["event"] == original
    assert failure_message["event"] == original
    assert failure_message["event"] is not original
    assert result["success"] is False
    assert result["data"]["destinations"] == ["integration_good"]
    assert result["data"]["failed_destinations"] == [
        {"queue": "integration_bad", "reason": "destination unavailable"}
    ]
    assert result["data"]["failure_recorded"] is True
