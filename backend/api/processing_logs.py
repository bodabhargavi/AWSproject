from dataclasses import asdict

from fastapi import APIRouter, Query, Request
from backend.auth.security import enforce_role

router = APIRouter(tags=["event traceability"])


@router.get("/api/processing-logs")
def processing_logs(request: Request, event_id: str | None = None, event_type: str | None = None,
                    consumer_name: str | None = None, status: str | None = None,
                    limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)) -> dict:
    user = request.state.user
    if user.role == "producer":
        owned = request.app.state.services.repository.owned_event_ids(user.id)
    elif user.role == "consumer":
        consumer_name = user.assigned_consumer
        owned = None
    else:
        enforce_role(user, "administrator")
        owned = None
    rows = request.app.state.services.repository.list_processing_logs(
        event_id=event_id, event_type=event_type, consumer_name=consumer_name,
        status=status, limit=limit, offset=offset,
    )
    if user.role == "producer":
        rows = [row for row in rows if row.event_id in owned]
    elif user.role == "consumer":
        rows = [row for row in rows if row.consumer_name == consumer_name]
    return {"success": True, "message": "Processing logs loaded", "data": [asdict(row) for row in rows]}


@router.get("/api/events/{event_id}/history")
def event_history(event_id: str, request: Request) -> dict:
    repository = request.app.state.services.repository
    user = request.state.user
    if user.role == "producer" and not repository.owns_event(event_id, user.id):
        from fastapi import HTTPException
        raise HTTPException(404, "Event history not found")
    if user.role == "consumer" and event_id not in repository.event_ids_for_consumer(user.assigned_consumer):
        from fastapi import HTTPException
        raise HTTPException(404, "Event history not found")
    if user.role == "administrator":
        enforce_role(user, "administrator")
    archive = repository.get_archive(event_id)
    logs = repository.list_processing_logs(event_id=event_id, limit=1000)
    replays = repository.list_replay_logs(event_id=event_id, limit=1000)
    if archive is None and not logs and not replays:
        return {"success": False, "message": "Event history not found", "data": None}
    return {"success": True, "message": "Event history loaded", "data": {
        "eventId": event_id, "archive": asdict(archive) if archive else None,
        "processingAttempts": [asdict(row) for row in reversed(logs)],
        "replays": [asdict(row) for row in reversed(replays)],
    }}
