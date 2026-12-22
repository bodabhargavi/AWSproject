from dataclasses import asdict

from fastapi import APIRouter, Query, Request

router = APIRouter(tags=["event replay"])


@router.post("/api/replay/{event_id}")
def replay_event(event_id: str, request: Request, replayed_by: str = Query("operator", min_length=1)) -> dict:
    result = request.app.state.services.replay.replay(event_id, replayed_by=replayed_by)
    return {"success": result["success"], "message": result["message"], "data": result}


@router.get("/api/replay/logs")
def replay_logs(request: Request, event_id: str | None = None,
                limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)) -> dict:
    rows = request.app.state.services.repository.list_replay_logs(event_id=event_id, limit=limit, offset=offset)
    return {"success": True, "message": "Replay logs loaded", "data": [asdict(row) for row in rows]}
