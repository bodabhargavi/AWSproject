from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Query, Request
from backend.auth.security import enforce_role
from backend.shared.constants import CONSUMER_EVENT_TYPES

router = APIRouter(tags=["event archive"])


@router.get("/api/archive")
def list_archive(request: Request, limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)) -> dict:
    repository = request.app.state.services.repository
    rows = repository.list_archive(limit=1000 if request.state.user.role != "administrator" else limit,
                                   offset=0 if request.state.user.role != "administrator" else offset)
    if request.state.user.role == "producer":
        allowed = repository.owned_event_ids(request.state.user.id)
        rows = [row for row in rows if row.event_id in allowed]
    elif request.state.user.role == "consumer":
        consumer_name = request.state.user.assigned_consumer
        allowed = repository.event_ids_for_consumer(consumer_name)
        event_types = CONSUMER_EVENT_TYPES.get(consumer_name, set())
        rows = [row for row in rows if row.event_id in allowed or row.event_type in event_types]
    else:
        enforce_role(request.state.user, "administrator")
    if request.state.user.role != "administrator":
        rows = rows[offset:offset + limit]
    return {"success": True, "message": "Archive loaded", "data": [asdict(row) for row in rows]}


@router.get("/api/archive/{event_id}")
def get_archive(event_id: str, request: Request) -> dict:
    user = request.state.user
    row = request.app.state.services.repository.get_archive(event_id)
    if user.role == "producer":
        allowed = request.app.state.services.repository.owns_event(event_id, user.id)
    elif user.role == "consumer":
        allowed = (event_id in request.app.state.services.repository.event_ids_for_consumer(user.assigned_consumer)
                   or (row is not None and row.event_type in CONSUMER_EVENT_TYPES.get(user.assigned_consumer, set())))
    else:
        enforce_role(user, "administrator")
        allowed = True
    if not allowed:
        raise HTTPException(404, "Archived event not found")
    if row is None:
        raise HTTPException(404, "Archived event not found")
    return {"success": True, "message": "Archived event loaded", "data": asdict(row)}
