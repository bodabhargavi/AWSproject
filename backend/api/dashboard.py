from fastapi import APIRouter, HTTPException, Request

router = APIRouter(tags=["dashboard"])


@router.get("/api/dashboard/stats")
def dashboard_stats(request: Request) -> dict:
    user = request.state.user
    if user.role == "producer":
        raise HTTPException(403, "Producer accounts use the event publishing view")
    services = request.app.state.services
    data = services.repository.processing_stats()
    if user.role == "consumer":
        consumer = services.consumers[user.assigned_consumer]
        own = data["consumer_statistics"].get(consumer.consumer_name, {"total": 0, "successful": 0, "failed": 0})
        data["consumer_statistics"] = {consumer.consumer_name: own}
        data["total_events_processed"] = own["total"]
        data["successful_processing_count"] = own["successful"]
        data["failed_processing_count"] = own["failed"]
        data["queues"] = services.queue.get_queue_stats(consumer.queue_name)
        data["events_awaiting_processing"] = data["queues"]["pendingMessages"]
        data["dead_letter_events"] = sum(1 for row in services.repository.list_dead_letters(limit=1000)
                                          if row.consumer_name == consumer.consumer_name)
        return {"success": True, "message": "Dashboard statistics loaded", "data": data}
    data["queues"] = services.queue.get_queue_stats()
    consumer_queues = {consumer.queue_name for consumer in services.consumers.values()}
    data["events_awaiting_processing"] = sum(
        row["pendingMessages"] for row in data["queues"] if row["queueName"] in consumer_queues
    )
    data["dead_letter_events"] = services.repository.count_dead_letters()
    return {"success": True, "message": "Dashboard statistics loaded", "data": data}
