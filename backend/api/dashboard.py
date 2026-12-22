from fastapi import APIRouter, Request

router = APIRouter(tags=["dashboard"])


@router.get("/api/dashboard/stats")
def dashboard_stats(request: Request) -> dict:
    services = request.app.state.services
    data = services.repository.processing_stats()
    data["queues"] = services.queue.get_queue_stats()
    consumer_queues = {consumer.queue_name for consumer in services.consumers.values()}
    data["events_awaiting_processing"] = sum(
        row["pendingMessages"] for row in data["queues"] if row["queueName"] in consumer_queues
    )
    data["dead_letter_events"] = services.repository.count_dead_letters()
    return {"success": True, "message": "Dashboard statistics loaded", "data": data}
