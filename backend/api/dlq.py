from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Query, Request
from backend.auth.security import enforce_role

router = APIRouter(tags=["dead-letter queue"])


@router.get("/api/dlq")
def list_dlq(request: Request, limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)) -> dict:
    rows = request.app.state.services.repository.list_dead_letters(limit=limit, offset=offset)
    user = request.state.user
    if user.role == "consumer":
        rows = [row for row in rows if row.consumer_name == user.assigned_consumer]
    elif user.role == "producer":
        owned = request.app.state.services.repository.owned_event_ids(user.id)
        rows = [row for row in rows if row.event_id in owned]
    else:
        enforce_role(user, "administrator")
    return {"success": True, "message": "Dead-letter events loaded", "data": [asdict(row) for row in rows]}


@router.get("/api/dlq/{event_id}")
def get_dlq(event_id: str, request: Request) -> dict:
    rows = request.app.state.services.repository.get_dead_letters(event_id)
    user = request.state.user
    if user.role == "consumer":
        rows = [row for row in rows if row.consumer_name == user.assigned_consumer]
    elif user.role == "producer":
        if not request.app.state.services.repository.owns_event(event_id, user.id):
            rows = []
    else:
        enforce_role(user, "administrator")
    if not rows:
        raise HTTPException(404, "Dead-letter event not found")
    return {"success": True, "message": "Dead-letter event loaded", "data": [asdict(row) for row in rows]}
