from fastapi.testclient import TestClient

from backend.app import app
from backend.producer import EventProducer
from backend.auth import AuthService
from backend.runtime import build_services
from backend.validation import ContractValidationError, EventValidator
from infrastructure.local.adapters import build_local_services


def sample_order(**overrides):
    event = {
        "eventType": "OrderCreated",
        "schemaVersion": "1.0",
        "source": "order-service",
        "detail": {"orderId": "ORD501", "customerId": "CUS101", "amount": 2500, "currency": "INR"},
    }
    event.update(overrides)
    return event


def test_registry_supports_specified_versions():
    assert EventValidator().supported_contracts == {
        "OrderCreated": ["1.0", "2.0"], "PaymentCompleted": ["1.0"],
        "PaymentFailed": ["1.0"], "OrderCancelled": ["1.0"],
    }


def test_versioned_schema_accepts_supported_event_and_rejects_bad_details():
    validator = EventValidator()
    producer = EventProducer(validator, build_local_services().event_bus)
    event = producer.create_event(sample_order(schemaVersion="2.0"))
    producer.validate_event(event)
    event["detail"]["amount"] = "2500"
    try:
        producer.validate_event(event)
    except ContractValidationError as exc:
        assert any("amount" in message for message in exc.errors)
    else:
        raise AssertionError("incorrect amount type was accepted")


def test_unsupported_event_contract_is_rejected():
    producer = EventProducer(EventValidator(), build_local_services().event_bus)
    event = producer.create_event(sample_order(schemaVersion="3.0"))
    try:
        producer.validate_event(event)
    except ContractValidationError as exc:
        assert exc.code == "UNSUPPORTED_CONTRACT"
    else:
        raise AssertionError("unsupported contract was accepted")


def test_post_events_creates_uuid_and_utc_timestamp_then_publishes(tmp_path):
    services = build_services(str(tmp_path / "producer.sqlite"))
    app.state.services = services
    app.state.producer = EventProducer(EventValidator(), services.event_bus, services.repository)
    app.state.auth = AuthService(services.repository, "test-only-secret")
    user = app.state.auth.register_producer("producer@example.com", "test-password-123")
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": user.email, "password": "test-password-123"})
    response = client.post("/api/events", json=sample_order())
    assert response.status_code == 200
    event = response.json()["data"]["event"]
    assert len(event["eventId"]) == 36
    assert event["timestamp"].endswith("Z")
    assert services.repository.get(event["eventId"]) == event
    assert services.repository.list_validation_logs()[0]["status"] == "VALIDATED"


def test_invalid_event_is_rejected_and_validation_failure_is_recorded(tmp_path):
    services = build_services(str(tmp_path / "invalid-producer.sqlite"))
    app.state.services = services
    app.state.producer = EventProducer(EventValidator(), services.event_bus, services.repository)
    app.state.auth = AuthService(services.repository, "test-only-secret")
    user = app.state.auth.register_producer("producer@example.com", "test-password-123")
    client = TestClient(app)
    client.post("/api/auth/login", json={"email": user.email, "password": "test-password-123"})
    payload = sample_order()
    payload["detail"].pop("currency")
    response = client.post("/api/events", json=payload)
    assert response.status_code == 422
    assert response.json()["detail"]["error"]["code"] == "INVALID_EVENT"
    assert services.repository.list_archive() == []
    logs = client.get("/api/validation-logs").json()["data"]
    assert logs[-1]["status"] == "VALIDATION_FAILED"
