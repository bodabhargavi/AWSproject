from fastapi.testclient import TestClient

from backend.app import app
from backend.shared.constants import SERVICE_MODE_LOCAL


def test_health_reports_local_mode_without_cloud_setup() -> None:
    response = TestClient(app).get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["mode"] == SERVICE_MODE_LOCAL


def test_root_serves_dashboard_shell() -> None:
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert "Event Mesh" in response.text
    assert "No AWS credentials" in response.text


def test_local_services_are_wired() -> None:
    services = app.state.services

    assert services.event_bus.repository is services.event_repository
    receipt = services.queue_service.enqueue_event("phase1-check", {"eventId": "local"})
    message = services.queue_service.receive_event("phase1-check")
    assert message is not None
    assert message["receiptHandle"] == receipt
