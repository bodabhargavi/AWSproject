from fastapi.testclient import TestClient

from backend.app import app
from backend.auth import AuthService
from backend.producer import EventProducer
from backend.runtime import build_services
from backend.validation import EventValidator


def setup(tmp_path):
    services = build_services(str(tmp_path / "auth.sqlite"))
    app.state.services = services
    app.state.auth = AuthService(services.repository, "test-only-secret")
    app.state.producer = EventProducer(services.validator, services.event_bus, services.repository)
    app.state.settings = type("Settings", (), {"environment": "local", "adapter_mode": "local"})()
    return TestClient(app)


def login(client, email, password):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200


def test_public_signup_creates_producer_only_and_protected_routes_require_login(tmp_path):
    client = setup(tmp_path)
    assert client.get("/api/archive").status_code == 401
    created = client.post("/api/auth/register", json={"email": "one@example.com", "password": "producer-password-1"})
    assert created.status_code == 201
    assert created.json()["data"]["role"] == "producer"
    assert client.get("/api/auth/me").status_code == 401
    login(client, "one@example.com", "producer-password-1")
    assert client.get("/api/auth/me").json()["data"]["role"] == "producer"
    assert client.get("/api/consumers").status_code == 403
    assert client.post("/api/admin/users", json={}).status_code == 403


def test_producer_cannot_claim_or_read_another_producers_duplicate_event(tmp_path):
    client = setup(tmp_path)
    payload = {"eventId": "ca18c3c1-e692-4af3-8c5e-4e517cd9de22", "eventType": "OrderCreated",
               "schemaVersion": "1.0", "timestamp": "2026-12-21T10:00:00Z", "source": "test",
               "detail": {"orderId": "ORD-1", "customerId": "CUS-1", "amount": 5, "currency": "INR"}}
    client.post("/api/auth/register", json={"email": "first@example.com", "password": "producer-password-1"})
    login(client, "first@example.com", "producer-password-1")
    assert client.post("/api/events", json=payload).status_code == 200
    client.post("/api/auth/logout")
    client.post("/api/auth/register", json={"email": "second@example.com", "password": "producer-password-2"})
    login(client, "second@example.com", "producer-password-2")
    assert client.post("/api/events", json=payload).status_code == 409
    assert client.get(f"/api/events/{payload['eventId']}").status_code == 404


def test_consumer_can_access_only_assigned_consumer_and_queue(tmp_path):
    client = setup(tmp_path)
    app.state.auth.create_user("consumer@example.com", "consumer-password-1", "consumer", "OrderConsumer")
    app.state.auth.create_user("admin@example.com", "administrator-password-1", "administrator")
    login(client, "consumer@example.com", "consumer-password-1")
    queues = client.get("/api/queues").json()["data"]
    assert [row["queueName"] for row in queues] == ["order_processing_queue"]
    assert client.get("/api/consumers/order").status_code == 200
    assert client.get("/api/consumers/delivery").status_code == 403
    assert client.post("/api/queues/delivery_queue/process").status_code == 403
    assert client.get("/api/admin/users").status_code == 403


def test_consumer_event_view_shows_only_event_types_for_assigned_handler(tmp_path):
    client = setup(tmp_path)
    app.state.auth.create_user("consumer@example.com", "consumer-password-1", "consumer", "OrderConsumer")
    app.state.auth.create_user("admin@example.com", "administrator-password-1", "administrator")
    login(client, "admin@example.com", "administrator-password-1")
    for event_type, order_id in (("OrderCreated", "O1"), ("PaymentFailed", "P1")):
        response = client.post("/api/events", json={"eventType": event_type, "schemaVersion": "1.0",
            "source": "test", "detail": {"orderId": order_id, "customerId": "C1", "amount": 1,
                                              "currency": "INR", "paymentId": "P1", "reason": "declined"}})
        assert response.status_code == 200
    login(client, "consumer@example.com", "consumer-password-1")
    result = client.get("/api/consumers/OrderConsumer/events").json()["data"]
    assert [row["event_type"] for row in result] == ["OrderCreated"]
    assert client.get("/api/consumers/NotificationConsumer/events").status_code == 403


def test_admin_can_create_consumer_and_assign_valid_consumer_only(tmp_path):
    client = setup(tmp_path)
    app.state.auth.create_user("admin@example.com", "administrator-password-1", "administrator")
    login(client, "admin@example.com", "administrator-password-1")
    response = client.post("/api/admin/users", json={"email": "worker@example.com", "password": "consumer-password-1",
                                                     "role": "consumer", "assigned_consumer": "DeliveryConsumer"})
    assert response.status_code == 201
    assert response.json()["data"]["assigned_consumer"] == "DeliveryConsumer"
    invalid = client.post("/api/admin/users", json={"email": "bad@example.com", "password": "consumer-password-1",
                                                     "role": "consumer", "assigned_consumer": "anything"})
    assert invalid.status_code == 422
