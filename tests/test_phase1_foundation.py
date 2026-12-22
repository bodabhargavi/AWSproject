from fastapi.testclient import TestClient

from backend.app import app
from backend.shared.constants import SERVICE_MODE_LOCAL


def test_health_reports_local_mode_without_cloud_setup():
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["mode"] == SERVICE_MODE_LOCAL


def test_root_serves_live_consumer_dashboard():
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert "Consumer monitoring" in response.text
    assert "/api/consumers/stats" in response.text or "app.js" in response.text


def test_runtime_uses_member2_adapters():
    services = app.state.services
    assert services.event_bus.__class__.__name__ == "Member2EventBusAdapter"
    assert services.queue.__class__.__name__ == "Member2QueueAdapter"
    assert len(services.consumers) == 4
