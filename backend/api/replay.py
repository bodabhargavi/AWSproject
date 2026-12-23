from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Query, Request
from backend.auth.security import enforce_role
from backend.shared.constants import CONSUMER_EVENT_TYPES

router = APIRouter(tags=["event replay"])


@router.post("/api/replay/{event_id}")
def replay_event(event_id: str, request: Request, replayed_by: str = Query("operator", min_length=1)) -> dict:
    user = request.state.user
    repository = request.app.state.services.repository
    if user.role == "producer" and not repository.owns_event(event_id, user.id):
        raise HTTPException(404, "Event not found")
    if user.role == "consumer":
        archived = repository.get_archive(event_id)
        if (event_id not in repository.event_ids_for_consumer(user.assigned_consumer)
                and (archived is None or archived.event_type not in CONSUMER_EVENT_TYPES.get(user.assigned_consumer, set()))):
            raise HTTPException(404, "Event not found")
    if user.role not in {"producer", "consumer", "administrator"}:
        enforce_role(user, "administrator")
    result = request.app.state.services.replay.replay(event_id, replayed_by=user.email)
    return {"success": result["success"], "message": result["message"], "data": result}


@router.get("/api/replay/logs")
def replay_logs(request: Request, event_id: str | None = None,
                limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)) -> dict:
    rows = request.app.state.services.repository.list_replay_logs(event_id=event_id, limit=limit, offset=offset)
    user = request.state.user
    if user.role == "producer":
        owned = request.app.state.services.repository.owned_event_ids(user.id)
        rows = [row for row in rows if row.event_id in owned]
    elif user.role == "consumer":
        owned = request.app.state.services.repository.event_ids_for_consumer(user.assigned_consumer)
        rows = [row for row in rows if row.event_id in owned]
    else:
        enforce_role(user, "administrator")
    return {"success": True, "message": "Replay logs loaded", "data": [asdict(row) for row in rows]}
