import json

from backend.database import Database, SQLiteRepository


def sample_event(event_id="evt-1"):
    return {
        "eventId": event_id,
        "eventType": "OrderCreated",
        "schemaVersion": "1.0",
        "timestamp": "2026-12-21T10:00:00Z",
        "source": "order-service",
        "detail": {"orderId": "ORD501", "amount": 2500},
    }


def repo(tmp_path):
    return SQLiteRepository(Database(tmp_path / "event_mesh.db"))


def test_archive_preserves_original_payload_and_avoids_duplicates(tmp_path):
    repository = repo(tmp_path)
    original = json.dumps(sample_event(), ensure_ascii=False, indent=2)
    first = repository.archive_event(original)
    second = repository.archive_event(sample_event())
    assert first.payload == original
    assert second.id == first.id
    assert len(repository.list_archive()) == 1


def test_processing_log_is_recorded_and_updated(tmp_path):
    repository = repo(tmp_path)
    log = repository.record_processing_attempt(
        event_id="evt-1", event_type="OrderCreated", consumer_name="OrderConsumer",
        queue_name="order_processing_queue", attempt_number=1,
    )
    finished = repository.finish_processing_attempt(log.id, status="FAILED", error_message="temporary")
    assert finished.status == "FAILED"
    assert finished.error_message == "temporary"
    assert finished.processed_at is not None
    assert repository.list_processing_logs(event_id="evt-1")[0].id == log.id


def test_idempotency_is_per_consumer(tmp_path):
    repository = repo(tmp_path)
    assert repository.mark_processed("evt-1", "OrderConsumer") is True
    assert repository.mark_processed("evt-1", "OrderConsumer") is False
    assert repository.was_processed("evt-1", "OrderConsumer")
    assert repository.mark_processed("evt-1", "DeliveryConsumer") is True


def test_success_completion_updates_log_and_idempotency_together(tmp_path):
    repository = repo(tmp_path)
    log = repository.record_processing_attempt(
        event_id="evt-atomic", event_type="OrderCreated", consumer_name="OrderConsumer",
        queue_name="order_processing_queue", attempt_number=1,
    )
    assert repository.complete_processing_attempt(log.id, event_id="evt-atomic", consumer_name="OrderConsumer")
    assert repository.was_processed("evt-atomic", "OrderConsumer")
    assert repository.list_processing_logs(event_id="evt-atomic")[0].status == "SUCCESS"


def test_dlq_and_replay_records_persist(tmp_path):
    repository = repo(tmp_path)
    event = sample_event()
    failed = repository.add_dead_letter(
        event_id="evt-1", event_type="OrderCreated", consumer_name="OrderConsumer",
        payload=event, error_message="failed", retry_count=3,
    )
    replay = repository.record_replay(event_id="evt-1", replayed_by="operator", replay_status="SUBMITTED")
    assert json.loads(failed.payload) == event
    assert failed.retry_count == 3
    assert repository.list_dead_letters()[0].id == failed.id
    assert repository.list_replay_logs(event_id="evt-1")[0].id == replay.id
