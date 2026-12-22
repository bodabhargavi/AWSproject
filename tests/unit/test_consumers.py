import pytest

from backend.consumers import CancellationConsumer, DeliveryConsumer, NotificationConsumer, OrderConsumer
from backend.database import Database, SQLiteRepository
from backend.integration.member2_adapters import Member2QueueAdapter
from queues.constants import CANCELLATION_QUEUE, DELIVERY_QUEUE, NOTIFICATION_QUEUE, ORDER_PROCESSING_QUEUE
from queues.queue_manager import enqueue_event


@pytest.fixture(autouse=True)
def clean_queues():
    from queues import queue_manager
    with queue_manager._lock:
        for messages in queue_manager._queues.values():
            messages.clear()
        queue_manager._in_flight.clear()
    yield
    with queue_manager._lock:
        for messages in queue_manager._queues.values():
            messages.clear()
        queue_manager._in_flight.clear()


@pytest.fixture
def make_consumer(tmp_path):
    repository = SQLiteRepository(Database(tmp_path / "consumer.sqlite"))
    queue = Member2QueueAdapter()
    return lambda cls: (cls(repository, queue), repository)


def event(event_type, event_id):
    return {"eventId": event_id, "eventType": event_type, "schemaVersion": "1.0",
            "timestamp": "2026-12-21T10:00:00Z", "source": "test", "detail": {"orderId": "O1"}}


@pytest.mark.parametrize("cls,event_type,queue_name", [
    (OrderConsumer, "OrderCreated", ORDER_PROCESSING_QUEUE),
    (DeliveryConsumer, "PaymentCompleted", DELIVERY_QUEUE),
    (NotificationConsumer, "PaymentFailed", NOTIFICATION_QUEUE),
    (CancellationConsumer, "OrderCancelled", CANCELLATION_QUEUE),
])
def test_each_consumer_handles_its_event_type(make_consumer, cls, event_type, queue_name):
    consumer, repository = make_consumer(cls)
    enqueue_event(queue_name, event(event_type, f"id-{event_type}"))
    result = consumer.process_one()
    assert result["status"] == "SUCCESS"
    assert repository.was_processed(result["eventId"], consumer.consumer_name)
    assert repository.get_archive(result["eventId"]) is not None


def test_consumer_only_reads_its_designated_queue(make_consumer):
    consumer, _ = make_consumer(OrderConsumer)
    enqueue_event(DELIVERY_QUEUE, event("PaymentCompleted", "delivery-only"))
    assert consumer.process_one() is None


def test_successfully_processed_duplicate_is_acknowledged_without_redo(make_consumer):
    consumer, repository = make_consumer(OrderConsumer)
    item = event("OrderCreated", "duplicate-event")
    enqueue_event(ORDER_PROCESSING_QUEUE, item)
    assert consumer.process_one()["status"] == "SUCCESS"
    enqueue_event(ORDER_PROCESSING_QUEUE, item)
    assert consumer.process_one()["status"] == "DUPLICATE"
    assert len(repository.list_processing_logs(event_id="duplicate-event")) == 2
    assert repository.was_processed("duplicate-event", "OrderConsumer")


def test_failure_retries_three_times_then_moves_to_dlq(make_consumer):
    consumer, repository = make_consumer(OrderConsumer)
    enqueue_event(ORDER_PROCESSING_QUEUE, event("OrderCreated", "failed-event"))
    outcomes = consumer.process_available(force_failure=True)
    assert [row["status"] for row in outcomes] == ["RETRYING", "RETRYING", "DLQ"]
    logs = repository.list_processing_logs(event_id="failed-event")
    assert [row.attempt_number for row in reversed(logs)] == [1, 2, 3]
    dlq = repository.get_dead_letters("failed-event")
    assert len(dlq) == 1 and dlq[0].retry_count == 3


def test_consumer_failure_does_not_block_another_consumer(make_consumer):
    order, _ = make_consumer(OrderConsumer)
    delivery, repository = make_consumer(DeliveryConsumer)
    enqueue_event(ORDER_PROCESSING_QUEUE, event("OrderCreated", "order-fail"))
    enqueue_event(DELIVERY_QUEUE, event("PaymentCompleted", "payment-ok"))
    assert order.process_one(force_failure=True)["status"] == "RETRYING"
    assert delivery.process_one()["status"] == "SUCCESS"
    assert repository.was_processed("payment-ok", "DeliveryConsumer")
