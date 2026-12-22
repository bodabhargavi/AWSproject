from fastapi.testclient import TestClient

from backend.app import app
from backend.producer import EventProducer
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


def test_post_events_creates_uuid_and_utc_timestamp_then_publishes():
    services = build_local_services()
    app.state.services = services
    app.state.producer = EventProducer(EventValidator(), services.event_bus, services.event_repository)
    response = TestClient(app).post("/api/events", json=sample_order())
    assert response.status_code == 200
    event = response.json()["data"]["event"]
    assert len(event["eventId"]) == 36
    assert event["timestamp"].endswith("Z")
    assert services.event_repository.get(event["eventId"]) == event
    assert app.state.producer.event_repository.validation_logs[-1]["status"] == "VALIDATED"


def test_invalid_event_is_rejected_and_validation_failure_is_recorded():
    services = build_local_services()
    app.state.services = services
    app.state.producer = EventProducer(EventValidator(), services.event_bus, services.event_repository)
    payload = sample_order()
    payload["detail"].pop("currency")
    response = TestClient(app).post("/api/events", json=payload)
    assert response.status_code == 422
    assert response.json()["detail"]["error"]["code"] == "INVALID_EVENT"
    assert services.event_repository.list_events() == []
    logs = TestClient(app).get("/api/validation-logs").json()["data"]
    assert logs[-1]["status"] == "VALIDATION_FAILED"
