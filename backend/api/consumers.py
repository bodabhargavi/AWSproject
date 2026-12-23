from fastapi import APIRouter, HTTPException, Query, Request

from backend.runtime import resolve_consumer
from backend.auth.security import enforce_consumer, enforce_role
from dataclasses import asdict
from backend.shared.constants import CONSUMER_EVENT_TYPES

router = APIRouter(tags=["consumers"])

@router.get("/api/consumers/stats")
def consumer_stats(request: Request) -> dict:
    enforce_role(request.state.user, "consumer", "administrator")
    services = request.app.state.services
    stats = services.repository.processing_stats()
    queue_stats = services.queue.get_queue_stats()
    pending_by_queue = {row["queueName"]: row["pendingMessages"] for row in queue_stats}
    stats["events_awaiting_processing"] = sum(
        pending_by_queue.get(consumer.queue_name, 0) for consumer in services.consumers.values()
    )
    stats["consumer_statistics"] = {
        consumer.consumer_name: {
            **stats["consumer_statistics"].get(consumer.consumer_name, {"total": 0, "successful": 0, "failed": 0}),
            "queue": consumer.queue_name, "queue_pending": pending_by_queue.get(consumer.queue_name, 0),
            "status": consumer.status,
        }
        for consumer in services.consumers.values()
    }
    if request.state.user.role == "consumer":
        name = request.state.user.assigned_consumer
        stats["consumer_statistics"] = {name: stats["consumer_statistics"][name]}
        own = stats["consumer_statistics"][name]
        stats.update({"total_events_processed": own["total"], "successful_processing_count": own["successful"],
                      "failed_processing_count": own["failed"], "events_awaiting_processing": own["queue_pending"]})
    return {"success": True, "message": "Consumer statistics loaded", "data": stats}


@router.get("/api/consumers")
def list_consumers(request: Request) -> dict:
    services = request.app.state.services
    stats = services.repository.processing_stats()["consumer_statistics"]
    data = [{"consumer": consumer.consumer_name, "queue": consumer.queue_name, "status": consumer.status,
             **stats.get(consumer.consumer_name, {"total": 0, "successful": 0, "failed": 0})}
            for consumer in services.consumers.values()]
    if request.state.user.role == "consumer":
        data = [row for row in data if row["consumer"] == request.state.user.assigned_consumer]
    else:
        enforce_role(request.state.user, "administrator")
    return {"success": True, "message": "Consumers loaded", "data": data}


@router.get("/api/consumers/{consumer_name}")
def get_consumer(consumer_name: str, request: Request) -> dict:
    services = request.app.state.services
    consumer = resolve_consumer(services, consumer_name)
    if consumer is None:
        raise HTTPException(404, "Consumer not found")
    enforce_consumer(request.state.user, consumer.consumer_name)
    stats = services.repository.processing_stats()["consumer_statistics"].get(
        consumer.consumer_name, {"total": 0, "successful": 0, "failed": 0}
    )
    return {"success": True, "message": "Consumer loaded", "data": {"consumer": consumer.consumer_name,
            "queue": consumer.queue_name, "status": consumer.status, **stats}}


@router.get("/api/consumers/{consumer_name}/events")
def consumer_events(consumer_name: str, request: Request, limit: int = Query(100, ge=1, le=1000)) -> dict:
    services = request.app.state.services
    consumer = resolve_consumer(services, consumer_name)
    if consumer is None:
        raise HTTPException(404, "Consumer not found")
    enforce_consumer(request.state.user, consumer.consumer_name)
    event_types = CONSUMER_EVENT_TYPES[consumer.consumer_name]
    records = services.repository.list_archive(limit=1000)
    rows = [asdict(record) for record in records if record.event_type in event_types][:limit]
    return {"success": True, "message": "Consumer events loaded", "data": rows}


@router.post("/api/consumers/{consumer_name}/process")
def process_consumer(consumer_name: str, request: Request, limit: int = Query(100, ge=1, le=1000),
                     simulate_failure: bool = Query(False)) -> dict:
    consumer = resolve_consumer(request.app.state.services, consumer_name)
    if consumer is None:
        raise HTTPException(404, "Consumer not found")
    enforce_consumer(request.state.user, consumer.consumer_name)
    if simulate_failure and request.app.state.settings.environment != "local":
        raise HTTPException(400, "Failure simulation is available only in local development")
    outcomes = consumer.process_available(limit=limit, force_failure=simulate_failure)
    return {"success": True, "message": "Consumer queue processed", "data": {"consumer": consumer.consumer_name,
            "processedCount": len(outcomes), "outcomes": outcomes}}


@router.post("/api/consumers/process-all")
def process_all(request: Request, limit_per_consumer: int = Query(100, ge=1, le=1000)) -> dict:
    enforce_role(request.state.user, "administrator")
    outcomes = {}
    for consumer in request.app.state.services.consumers.values():
        try:
            outcomes[consumer.consumer_name] = consumer.process_available(limit=limit_per_consumer)
        except Exception as exc:
            outcomes[consumer.consumer_name] = [{"status": "FAILED", "error": str(exc) or type(exc).__name__}]
    return {"success": True, "message": "Consumer queues processed", "data": outcomes}
