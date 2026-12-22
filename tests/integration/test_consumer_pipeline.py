import pytest

from backend.consumers import OrderConsumer
from backend.database import Database, SQLiteRepository
from backend.integration.member2_adapters import Member2EventBusAdapter, Member2QueueAdapter
from backend.replay.replay_service import ReplayService
from queues.constants import ORDER_PROCESSING_QUEUE
from queues.queue_manager import receive_event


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


def test_replay_uses_member2_bus_and_routes_original_event(tmp_path):
    repository = SQLiteRepository(Database(tmp_path / "pipeline.sqlite"))
    replay = ReplayService(repository, Member2EventBusAdapter())
    event_id = "2184d5c4-efad-4f06-9c43-165932192091"
    event = {"eventId": event_id, "eventType": "OrderCreated", "schemaVersion": "1.0",
             "timestamp": "2026-12-21T10:00:00Z", "source": "test",
             "detail": {"orderId": "O1", "customerId": "C1", "amount": 25, "currency": "INR"}}
    repository.archive_event(event)
    result = replay.replay(event_id, replayed_by="test")
    assert result["success"] is True
    assert receive_event(ORDER_PROCESSING_QUEUE)["event"] == event
    assert repository.list_replay_logs(event_id=event_id)[0].replay_status == "SUBMITTED"


def test_replayed_event_can_be_processed_by_consumer(tmp_path):
    repository = SQLiteRepository(Database(tmp_path / "pipeline.sqlite"))
    event_id = "3c72b07a-cbce-4266-9786-65e079374844"
    event = {"eventId": event_id, "eventType": "OrderCreated", "schemaVersion": "1.0",
             "timestamp": "2026-12-21T10:00:00Z", "source": "test",
             "detail": {"orderId": "O2", "customerId": "C2", "amount": 30, "currency": "INR"}}
    repository.archive_event(event)
    ReplayService(repository, Member2EventBusAdapter()).replay(event_id)
    outcome = OrderConsumer(repository, Member2QueueAdapter()).process_one()
    assert outcome["status"] == "SUCCESS"
    assert repository.was_processed(event_id, "OrderConsumer")


def test_replay_revalidates_archive_before_shared_bus_publish(tmp_path):
    class BusSpy:
        published = False

        def publish(self, event):
            self.published = True
            return {"success": True}

    repository = SQLiteRepository(Database(tmp_path / "pipeline.sqlite"))
    bus = BusSpy()
    invalid = {"eventId": "invalid-replay", "eventType": "OrderCreated", "schemaVersion": "1.0",
               "timestamp": "2026-12-21T10:00:00Z", "source": "test", "detail": {"orderId": "O1"}}
    repository.archive_event(invalid)
    result = ReplayService(repository, bus).replay("invalid-replay")
    assert result["success"] is False
    assert bus.published is False
    assert repository.list_validation_logs()[0]["status"] == "VALIDATION_FAILED"
