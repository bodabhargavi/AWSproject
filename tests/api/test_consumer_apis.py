import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.runtime import build_services
from queues.constants import ORDER_PROCESSING_QUEUE
from queues.queue_manager import enqueue_event


@pytest.fixture(autouse=True)
def api_runtime(tmp_path):
    from queues import queue_manager
    with queue_manager._lock:
        for messages in queue_manager._queues.values():
            messages.clear()
        queue_manager._in_flight.clear()
    app.state.services = build_services(str(tmp_path / "api.sqlite"))
    app.state.settings = type("Settings", (), {"environment": "local"})()
    yield
    with queue_manager._lock:
        for messages in queue_manager._queues.values():
            messages.clear()
        queue_manager._in_flight.clear()


def test_consumer_and_traceability_endpoints():
    client = TestClient(app)
    event = {"eventId": "api-1", "eventType": "OrderCreated", "schemaVersion": "1.0",
             "timestamp": "2026-12-21T10:00:00Z", "source": "test", "detail": {"orderId": "O1"}}
    enqueue_event(ORDER_PROCESSING_QUEUE, event)
    assert client.get("/api/consumers").status_code == 200
    assert client.get("/api/consumers/order").json()["data"]["consumer"] == "OrderConsumer"
    assert client.post("/api/consumers/order/process").json()["data"]["processedCount"] == 1
    assert client.get("/api/processing-logs?event_id=api-1").json()["data"][0]["status"] == "SUCCESS"
    assert client.get("/api/events/api-1/history").json()["data"]["eventId"] == "api-1"
    assert client.get("/api/archive/api-1").json()["data"]["event_type"] == "OrderCreated"
    assert client.get("/api/dlq").json()["data"] == []
    stats = client.get("/api/consumers/stats").json()["data"]
    assert stats["successful_processing_count"] == 1


def test_dlq_and_replay_endpoints():
    client = TestClient(app)
    event = {"eventId": "api-dlq", "eventType": "OrderCreated", "schemaVersion": "1.0",
             "timestamp": "2026-12-21T10:00:00Z", "source": "test", "detail": {"orderId": "O1"}}
    enqueue_event(ORDER_PROCESSING_QUEUE, event)
    for _ in range(3):
        response = client.post("/api/consumers/order/process?simulate_failure=true")
        assert response.status_code == 200
    assert len(client.get("/api/dlq/api-dlq").json()["data"]) == 1
    assert client.post("/api/replay/api-dlq").json()["success"] is True
    assert client.get("/api/replay/logs?event_id=api-dlq").json()["data"]
