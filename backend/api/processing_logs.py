from dataclasses import asdict

from fastapi import APIRouter, Query, Request

router = APIRouter(tags=["event traceability"])


@router.get("/api/processing-logs")
def processing_logs(request: Request, event_id: str | None = None, event_type: str | None = None,
                    consumer_name: str | None = None, status: str | None = None,
                    limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)) -> dict:
    rows = request.app.state.services.repository.list_processing_logs(
        event_id=event_id, event_type=event_type, consumer_name=consumer_name,
        status=status, limit=limit, offset=offset,
    )
    return {"success": True, "message": "Processing logs loaded", "data": [asdict(row) for row in rows]}


@router.get("/api/events/{event_id}/history")
def event_history(event_id: str, request: Request) -> dict:
    repository = request.app.state.services.repository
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
