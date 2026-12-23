from fastapi import APIRouter, HTTPException, Query, Request

from backend.runtime import resolve_consumer
from backend.auth.security import enforce_consumer, enforce_role

router = APIRouter(tags=["queues"])


@router.get("/api/queues")
def list_queues(request: Request) -> dict:
    rows = request.app.state.services.queue.get_queue_stats()
    if request.state.user.role == "consumer":
        consumer = resolve_consumer(request.app.state.services, request.state.user.assigned_consumer or "")
        rows = [row for row in rows if consumer and row["queueName"] == consumer.queue_name]
    else:
        enforce_role(request.state.user, "administrator")
    return {"success": True, "message": "Queues loaded", "data": rows}


@router.get("/api/queues/{queue_name}")
def get_queue(queue_name: str, request: Request) -> dict:
    consumer = next((item for item in request.app.state.services.consumers.values() if item.queue_name == queue_name), None)
    if consumer is None:
        raise HTTPException(404, "Queue not found")
    enforce_consumer(request.state.user, consumer.consumer_name)
    try:
        row = request.app.state.services.queue.get_queue_stats(queue_name)
    except KeyError as exc:
        raise HTTPException(404, "Queue not found") from exc
    return {"success": True, "message": "Queue loaded", "data": row}


@router.post("/api/queues/{queue_name}/process")
def process_queue(queue_name: str, request: Request, limit: int = Query(100, ge=1, le=1000)) -> dict:
    consumer = next((item for item in request.app.state.services.consumers.values()
                     if item.queue_name == queue_name), None)
    if consumer is None:
        raise HTTPException(404, "No consumer is registered for this queue")
    enforce_consumer(request.state.user, consumer.consumer_name)
    outcomes = consumer.process_available(limit=limit)
    return {"success": True, "message": "Queue processed", "data": {
        "queue": queue_name, "processedCount": len(outcomes), "outcomes": outcomes,
    }}
