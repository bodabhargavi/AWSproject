"""FastAPI application setup and local service wiring."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi import Request
from fastapi.responses import JSONResponse

from backend.config import get_settings
from backend.api.events import router as events_router
from backend.api.queues import router as queues_router
from backend.api.routing import router as routing_router
from backend.api.dashboard import router as dashboard_router
from backend.api.archive import router as archive_router
from backend.api.consumers import router as consumers_router
from backend.api.dlq import router as dlq_router
from backend.api.processing_logs import router as processing_logs_router
from backend.api.replay import router as replay_router
from backend.api.auth import router as auth_router
from backend.api.admin_users import router as admin_users_router
from backend.auth import AuthService
from backend.runtime import build_services
from backend.producer import EventProducer

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"

settings = get_settings()
services = build_services(settings=settings)

app = FastAPI(
    title="Enterprise Event Mesh",
    description="Local foundation for a contract-driven enterprise event mesh.",
    version="0.1.0",
)
app.state.services = services
app.state.settings = settings
app.state.auth = AuthService(services.repository, settings.auth_secret)
app.state.producer = EventProducer(services.validator, services.event_bus, services.repository)
app.include_router(events_router)
app.include_router(queues_router)
app.include_router(routing_router)
app.include_router(dashboard_router)
app.include_router(consumers_router)
app.include_router(processing_logs_router)
app.include_router(archive_router)
app.include_router(dlq_router)
app.include_router(replay_router)
app.include_router(auth_router)
app.include_router(admin_users_router)
app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")


@app.middleware("http")
async def authenticate_api(request: Request, call_next):
    path = request.url.path
    open_paths = {"/api/health", "/api/auth/login", "/api/auth/register", "/api/auth/logout"}
    if path.startswith("/api/") and path not in open_paths and not path.startswith("/docs"):
        token = request.cookies.get("event_mesh_session")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            token = auth_header[7:] if auth_header.lower().startswith("bearer ") else None
        user = app.state.auth.resolve_token(token) if token else None
        if user is None:
            return JSONResponse(status_code=401, content={"detail": "Authentication required"})
        request.state.user = user
    return await call_next(request)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    """Serve the initial local monitoring dashboard shell."""
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    """Report application and adapter mode without requiring cloud credentials."""
    return {"status": "ok", "mode": settings.adapter_mode, "environment": settings.environment}
