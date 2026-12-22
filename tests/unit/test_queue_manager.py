import pytest

import queues.queue_manager as manager


@pytest.fixture(autouse=True)
def reset_queues():
    with manager._lock:
        manager._queues.clear()
        manager._in_flight.clear()
        manager._queues.update({name: manager.deque() for name in manager.QUEUE_NAMES})


def test_enqueue_receive_contract_and_empty_queue():
    event = {"eventId": "e1", "eventType": "OrderCreated"}
    assert manager.receive_event("order_processing_queue") is None
    manager.enqueue_event("order_processing_queue", event)
    message = manager.receive_event("order_processing_queue")
    assert set(message) == {"receipt_handle", "event", "attempt_count"}
    assert message["event"] == event
    assert message["attempt_count"] == 1
    assert manager.receive_event("order_processing_queue") is None


def test_acknowledge_removes_received_message():
    manager.enqueue_event("delivery_queue", {"eventId": "e2"})
    message = manager.receive_event("delivery_queue")
    assert manager.acknowledge_event("delivery_queue", message["receipt_handle"]) is True
    with pytest.raises(ValueError):
        manager.acknowledge_event("delivery_queue", message["receipt_handle"])


def test_reject_returns_message_with_incremented_attempt_count():
    manager.enqueue_event("notification_queue", {"eventId": "e3"})
    first = manager.receive_event("notification_queue")
    assert manager.reject_event("notification_queue", first["receipt_handle"], "failure") is True
    second = manager.receive_event("notification_queue")
    assert second["event"] == first["event"]
    assert second["attempt_count"] == 2


def test_wrong_receipt_queue_is_rejected():
    manager.enqueue_event("cancellation_queue", {"eventId": "e4"})
    message = manager.receive_event("cancellation_queue")
    with pytest.raises(ValueError):
        manager.acknowledge_event("delivery_queue", message["receipt_handle"])


def test_reject_with_invalid_receipt_handle_raises_value_error():
    with pytest.raises(ValueError, match="Unknown receipt handle"):
        manager.reject_event("order_processing_queue", "not-a-receipt", "failure")


def test_reject_with_receipt_from_another_queue_raises_value_error():
    manager.enqueue_event("cancellation_queue", {"eventId": "reject-wrong-queue"})
    message = manager.receive_event("cancellation_queue")
    with pytest.raises(ValueError, match="Unknown receipt handle"):
        manager.reject_event("delivery_queue", message["receipt_handle"], "failure")
    # A failed cross-queue rejection must leave the original message receivable
    # through its actual queue and receipt handle.
    assert manager.acknowledge_event("cancellation_queue", message["receipt_handle"]) is True


def test_queue_uses_defensive_copies_on_enqueue_and_receive():
    original = {"eventId": "copy", "detail": {"x": 1}}
    manager.enqueue_event("order_processing_queue", original)
    original["detail"]["x"] = 2
    first = manager.receive_event("order_processing_queue")
    assert first["event"]["detail"]["x"] == 1
    first["event"]["detail"]["x"] = 3
    manager.reject_event("order_processing_queue", first["receipt_handle"], "ignored by queue policy")
    second = manager.receive_event("order_processing_queue")
    assert second["event"]["detail"]["x"] == 1


def test_queue_stats_reports_pending_and_in_flight_messages():
    manager.enqueue_event("stats_queue", {"eventId": "stats-1"})
    received = manager.receive_event("stats_queue")
    assert manager.get_queue_stats("stats_queue") == {
        "queueName": "stats_queue", "pendingMessages": 0, "inFlightMessages": 1,
    }
    manager.acknowledge_event("stats_queue", received["receipt_handle"])
    assert manager.get_queue_stats("stats_queue")["inFlightMessages"] == 0
