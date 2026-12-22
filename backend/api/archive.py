from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Query, Request

router = APIRouter(tags=["event archive"])


@router.get("/api/archive")
def list_archive(request: Request, limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)) -> dict:
    rows = request.app.state.services.repository.list_archive(limit=limit, offset=offset)
    return {"success": True, "message": "Archive loaded", "data": [asdict(row) for row in rows]}


@router.get("/api/archive/{event_id}")
def get_archive(event_id: str, request: Request) -> dict:
    row = request.app.state.services.repository.get_archive(event_id)
    if row is None:
        raise HTTPException(404, "Archived event not found")
    return {"success": True, "message": "Archived event loaded", "data": asdict(row)}
