"""Route events to every matching local queue."""

import logging
from copy import deepcopy

from queues.queue_manager import enqueue_event
from queues.constants import EVENT_FAILURE_DLQ
from routing.routing_rules import matching_destinations

logger = logging.getLogger(__name__)
FAILURE_QUEUE = EVENT_FAILURE_DLQ


def route_event(event):
    """Route an event to matching queues; route unmatched/delivery failures to failure queue.

    Returns a common-shaped application result with destinations in ``data``.
    The event object is never modified; queues receive deep copies.
    """
    event_id = event.get("eventId") if isinstance(event, dict) else None
    if not isinstance(event, dict):
        return {"success": False, "status": "FAILED", "message": "Event must be an object", "eventId": None,
                "data": None, "error": {"code": "ROUTING_ERROR", "details": "Event must be a dictionary"}}
    try:
        destinations = matching_destinations(event)
    except Exception as exc:
        logger.exception("Routing rule evaluation failed")
        return _record_routing_failure(event, event_id, "Invalid routing rules", exc)
    if not destinations:
        reason = "No routing rule matched the event"
        logger.warning("%s: %s", reason, event_id)
        try:
            enqueue_event(FAILURE_QUEUE, deepcopy(event))
        except Exception as exc:
            logger.exception("Could not place unmatched event in failure queue")
            return {"success": False, "status": "FAILED", "message": "Unmatched event could not be recorded", "eventId": event_id,
                    "data": {"destinations": [], "failed_destinations": [{"queue": FAILURE_QUEUE, "reason": str(exc)}]},
                    "error": {"code": "ROUTING_ERROR", "details": str(exc)}}
        return {"success": False, "status": "FAILED", "message": reason, "eventId": event_id,
                "data": {"destinations": [FAILURE_QUEUE]}, "error": {"code": "UNMATCHED_EVENT", "details": reason}}
    delivered, failures = [], []
    for destination in destinations:
        try:
            enqueue_event(destination, deepcopy(event))
            delivered.append(destination)
        except Exception as exc:
            logger.exception("Delivery to %s failed", destination)
            failures.append({"queue": destination, "reason": str(exc)})
    if failures:
        failure_queue_error = None
        try:
            enqueue_event(FAILURE_QUEUE, deepcopy(event))
        except Exception as exc:
            failure_queue_error = {"queue": FAILURE_QUEUE, "reason": str(exc)}
            logger.exception("Could not place routing failure in failure queue")
        return {"success": False, "status": "FAILED", "message": "One or more queue deliveries failed", "eventId": event_id,
                "data": {"destinations": delivered, "failed_destinations": failures,
                         "failure_recorded": failure_queue_error is None,
                         "failure_queue_error": failure_queue_error},
                "error": {"code": "ROUTING_ERROR", "details": failures}}
    return {"success": True, "status": "SUCCESS", "message": "Event routed successfully", "eventId": event_id,
            "data": {"destinations": delivered}, "error": None}


def _record_routing_failure(event, event_id, message, cause):
    """Record a rule-evaluation failure without hiding failure-queue errors."""
    try:
        enqueue_event(FAILURE_QUEUE, deepcopy(event))
        recorded = True
        failure = None
    except Exception as exc:
        logger.exception("Could not record routing-rule failure")
        recorded = False
        failure = {"queue": FAILURE_QUEUE, "reason": str(exc)}
    return {"success": False, "status": "FAILED", "message": message, "eventId": event_id,
            "data": {"destinations": [], "failed_destinations": [], "failure_recorded": recorded,
                     "failure_queue_error": failure},
            "error": {"code": "ROUTING_ERROR", "details": str(cause)}}
