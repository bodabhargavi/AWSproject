from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Query, Request

router = APIRouter(tags=["dead-letter queue"])


@router.get("/api/dlq")
def list_dlq(request: Request, limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)) -> dict:
    rows = request.app.state.services.repository.list_dead_letters(limit=limit, offset=offset)
    return {"success": True, "message": "Dead-letter events loaded", "data": [asdict(row) for row in rows]}


@router.get("/api/dlq/{event_id}")
def get_dlq(event_id: str, request: Request) -> dict:
    rows = request.app.state.services.repository.get_dead_letters(event_id)
    if not rows:
        raise HTTPException(404, "Dead-letter event not found")
    return {"success": True, "message": "Dead-letter event loaded", "data": [asdict(row) for row in rows]}
