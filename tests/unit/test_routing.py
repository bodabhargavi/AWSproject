from copy import deepcopy

import pytest

import routing.router as router
from routing.routing_rules import configure_routing_rules, matching_destinations, reset_routing_rules


def setup_function():
    reset_routing_rules()


def teardown_function():
    reset_routing_rules()


def event(event_type, **extra):
    return {"eventId": "evt-1", "eventType": event_type, "schemaVersion": "1.0", "source": "svc", "detail": {"region": "IN"}, **extra}


def test_each_initial_event_routes_to_expected_queue():
    expected = {"OrderCreated": "order_processing_queue", "PaymentCompleted": "delivery_queue",
                "PaymentFailed": "notification_queue", "OrderCancelled": "cancellation_queue"}
    for kind, queue_name in expected.items():
        assert matching_destinations(event(kind)) == [queue_name]


def test_rules_support_envelope_and_detail_fields_and_fanout():
    rules = [
        {"conditions": {"source": "svc", "schemaVersion": "1.0", "detail.region": "IN"}, "destination": "one"},
        {"conditions": {"eventType": "OrderCreated"}, "destination": "two"},
    ]
    assert matching_destinations(event("OrderCreated"), rules) == ["one", "two"]


def test_router_fanout_preserves_original(monkeypatch):
    rules = [{"conditions": {"eventType": "OrderCreated"}, "destination": "a"},
             {"conditions": {"eventType": "OrderCreated"}, "destination": "b"}]
    source = event("OrderCreated")
    captured = []
    monkeypatch.setattr(router, "matching_destinations", lambda _: [r["destination"] for r in rules])
    monkeypatch.setattr(router, "enqueue_event", lambda q, e: captured.append((q, e)))
    result = router.route_event(source)
    assert result["success"] is True
    assert [q for q, _ in captured] == ["a", "b"]
    assert source == event("OrderCreated")
    assert all(e == source and e is not source for _, e in captured)


def test_unmatched_event_goes_to_failure_queue(monkeypatch):
    captured = []
    monkeypatch.setattr(router, "matching_destinations", lambda _: [])
    monkeypatch.setattr(router, "enqueue_event", lambda q, e: captured.append((q, deepcopy(e))))
    result = router.route_event(event("Unknown"))
    assert result["success"] is False
    assert captured[0][0] == "event_failure_dlq"


def test_delivery_failure_is_reported_and_preserved_in_failure_queue(monkeypatch):
    captured = []
    monkeypatch.setattr(router, "matching_destinations", lambda _: ["broken"])
    def enqueue(q, e):
        if q == "broken":
            raise RuntimeError("offline")
        captured.append(q)
    monkeypatch.setattr(router, "enqueue_event", enqueue)
    result = router.route_event(event("OrderCreated"))
    assert result["success"] is False
    assert captured == ["event_failure_dlq"]
    assert result["data"]["failed_destinations"] == [{"queue": "broken", "reason": "offline"}]
    assert result["data"]["failure_recorded"] is True


def test_runtime_configuration_controls_router(monkeypatch):
    captured = []
    configure_routing_rules([{"conditions": {"source": "special", "detail.value": 7}, "destination": "custom_queue"}])
    monkeypatch.setattr(router, "enqueue_event", lambda q, e: captured.append((q, e)))
    source = {"eventId": "cfg", "eventType": "Other", "source": "special", "detail": {"value": 7}}
    result = router.route_event(source)
    assert result["success"] is True
    assert [name for name, _ in captured] == ["custom_queue"]


def test_runtime_configured_fanout_through_router(monkeypatch):
    captured = []
    configure_routing_rules([
        {"conditions": {"eventType": "OrderCreated"}, "destination": "orders_a"},
        {"conditions": {"source": "svc", "detail.region": "IN"}, "destination": "orders_b"},
    ])
    monkeypatch.setattr(router, "enqueue_event", lambda queue_name, payload: captured.append((queue_name, payload)))
    original = event("OrderCreated")
    result = router.route_event(original)
    assert result["success"] is True
    assert result["data"]["destinations"] == ["orders_a", "orders_b"]
    assert [queue_name for queue_name, _ in captured] == ["orders_a", "orders_b"]
    assert all(payload == original and payload is not original for _, payload in captured)


def test_malformed_rules_are_rejected_and_router_records_direct_mutation_error(monkeypatch):
    import routing.routing_rules as rules_module
    with pytest.raises(ValueError):
        configure_routing_rules([{"conditions": {}, "destination": "bad"}])
    captured = []
    rules_module._active_rules[:] = [{"conditions": None, "destination": "bad"}]
    monkeypatch.setattr(router, "enqueue_event", lambda q, e: captured.append(q))
    result = router.route_event(event("OrderCreated"))
    assert result["success"] is False
    assert result["data"]["failure_recorded"] is True
    assert captured == ["event_failure_dlq"]


def test_partial_fanout_reports_success_and_failure(monkeypatch):
    monkeypatch.setattr(router, "matching_destinations", lambda _: ["good", "bad"])
    captured = []
    def enqueue(queue_name, payload):
        if queue_name == "bad":
            raise RuntimeError("offline")
        captured.append((queue_name, deepcopy(payload)))
    monkeypatch.setattr(router, "enqueue_event", enqueue)
    original = event("OrderCreated")
    result = router.route_event(original)
    assert [q for q, _ in captured] == ["good", "event_failure_dlq"]
    assert captured[0][1] == original
    assert captured[1][1] == original
    assert captured[1][1] is not original
    assert result["data"]["destinations"] == ["good"]
    assert result["data"]["failed_destinations"] == [{"queue": "bad", "reason": "offline"}]
    assert result["data"]["failure_recorded"] is True
