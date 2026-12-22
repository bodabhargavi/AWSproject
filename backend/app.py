"""FastAPI application setup and local service wiring."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import get_settings
from backend.shared.constants import SERVICE_MODE_LOCAL
from backend.api.events import router as events_router
from backend.api.queues import router as queues_router
from backend.api.routing import router as routing_router
from backend.api.dashboard import router as dashboard_router
from backend.api.archive import router as archive_router
from backend.api.consumers import router as consumers_router
from backend.api.dlq import router as dlq_router
from backend.api.processing_logs import router as processing_logs_router
from backend.api.replay import router as replay_router
from backend.runtime import build_services
from backend.producer import EventProducer
from backend.validation import EventValidator

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"

settings = get_settings()
services = build_services()

app = FastAPI(
    title="Enterprise Event Mesh",
    description="Local foundation for a contract-driven enterprise event mesh.",
    version="0.1.0",
)
app.state.services = services
app.state.settings = settings
app.state.producer = EventProducer(EventValidator(), services.event_bus, services.repository)
app.include_router(events_router)
app.include_router(queues_router)
app.include_router(routing_router)
app.include_router(dashboard_router)
app.include_router(consumers_router)
app.include_router(processing_logs_router)
app.include_router(archive_router)
app.include_router(dlq_router)
app.include_router(replay_router)
app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    """Serve the initial local monitoring dashboard shell."""
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    """Report application and adapter mode without requiring cloud credentials."""
    return {"status": "ok", "mode": SERVICE_MODE_LOCAL, "environment": settings.environment}
