import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.producer import EventProducer
from backend.runtime import build_services
from backend.auth import AuthService
from backend.validation import EventValidator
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
    app.state.auth = AuthService(app.state.services.repository, "test-only-secret")
    app.state.auth.create_user("admin@example.com", "test-password-123", "administrator")
    app.state.producer = EventProducer(app.state.services.validator, app.state.services.event_bus,
                                       app.state.services.repository)
    app.state.settings = type("Settings", (), {"environment": "local"})()
    yield
    with queue_manager._lock:
        for messages in queue_manager._queues.values():
            messages.clear()
        queue_manager._in_flight.clear()


def test_consumer_and_traceability_endpoints():
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": "admin@example.com", "password": "test-password-123"})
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
    client.post("/api/auth/login", json={"email": "admin@example.com", "password": "test-password-123"})
    event_id = "ca18c3c1-e692-4af3-8c5e-4e517cd9de22"
    event = {"eventId": event_id, "eventType": "OrderCreated", "schemaVersion": "1.0",
             "timestamp": "2026-12-21T10:00:00Z", "source": "test",
             "detail": {"orderId": "O1", "customerId": "C1", "amount": 25, "currency": "INR"}}
    enqueue_event(ORDER_PROCESSING_QUEUE, event)
    for _ in range(3):
        response = client.post("/api/consumers/order/process?simulate_failure=true")
        assert response.status_code == 200
    assert len(client.get(f"/api/dlq/{event_id}").json()["data"]) == 1
    assert client.post(f"/api/replay/{event_id}").json()["success"] is True
    assert client.get(f"/api/replay/logs?event_id={event_id}").json()["data"]


def test_post_event_validates_then_routes_and_archives_original_envelope():
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": "admin@example.com", "password": "test-password-123"})
    response = client.post("/api/events", json={
        "eventType": "OrderCreated", "schemaVersion": "1.0", "source": "api-test",
        "detail": {"orderId": "ORD-API", "customerId": "CUS-API", "amount": 99, "currency": "INR"},
    })
    assert response.status_code == 200
    event = response.json()["data"]["event"]
    assert event["eventId"] and event["timestamp"].endswith("Z")
    assert response.json()["data"]["publication"]["success"] is True
    archived = client.get(f"/api/archive/{event['eventId']}").json()["data"]
    assert __import__("json").loads(archived["payload"]) == event
    assert client.get("/api/validation-logs").json()["data"][0]["status"] == "VALIDATED"
    queue = client.get("/api/queues/order_processing_queue").json()["data"]
    assert queue["pendingMessages"] == 1
    assert client.get("/api/routing/rules").json()["data"]
    assert client.get("/api/dashboard/stats").json()["data"]["events_awaiting_processing"] == 1
    processed = client.post("/api/queues/order_processing_queue/process").json()["data"]["outcomes"]
    assert processed[0]["eventId"] == event["eventId"]
    assert processed[0]["status"] == "SUCCESS"
    assert client.get("/api/dashboard/stats").json()["data"]["successful_processing_count"] == 1


def test_post_invalid_event_does_not_route_and_is_logged():
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": "admin@example.com", "password": "test-password-123"})
    response = client.post("/api/events", json={
        "eventType": "OrderCreated", "schemaVersion": "9.0", "source": "api-test", "detail": {},
    })
    assert response.status_code == 422
    log = client.get("/api/validation-logs").json()["data"][0]
    assert log["status"] == "VALIDATION_FAILED"
    assert log["errors"]


def test_duplicate_event_id_does_not_republish_changed_payload():
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": "admin@example.com", "password": "test-password-123"})
    event = {
        "eventId": "f40cb7f2-efda-4f78-9b2b-4b2a19ee48b4",
        "eventType": "OrderCreated", "schemaVersion": "1.0",
        "timestamp": "2026-12-21T10:00:00Z", "source": "api-test",
        "detail": {"orderId": "ORD-DUP", "customerId": "CUS-DUP", "amount": 10, "currency": "INR"},
    }
    first = client.post("/api/events", json=event)
    second = client.post("/api/events", json=event)
    changed = {**event, "detail": {**event["detail"], "amount": 11}}
    conflict = client.post("/api/events", json=changed)
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["data"]["publication"]["status"] == "DUPLICATE"
    assert conflict.status_code == 422
    assert conflict.json()["detail"]["error"]["code"] == "EVENT_ID_CONFLICT"
    assert client.get("/api/queues/order_processing_queue").json()["data"]["pendingMessages"] == 1
