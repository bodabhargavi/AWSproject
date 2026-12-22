"""Thread-safe in-memory queue abstraction for local event delivery."""

from collections import deque
from threading import RLock
from uuid import uuid4
from copy import deepcopy

from queues.constants import QUEUE_NAMES

_queues = {name: deque() for name in QUEUE_NAMES}
_in_flight = {}
_lock = RLock()


def _ensure_queue(queue_name):
    if not isinstance(queue_name, str) or not queue_name:
        raise ValueError("queue_name must be a non-empty string")
    with _lock:
        _queues.setdefault(queue_name, deque())


def enqueue_event(queue_name, event):
    """Enqueue an event and return its receipt handle."""
    if not isinstance(event, dict):
        raise ValueError("event must be a dictionary")
    _ensure_queue(queue_name)
    with _lock:
        handle = str(uuid4())
        _queues[queue_name].append({"receipt_handle": handle, "event": deepcopy(event), "attempt_count": 1})
        return handle


def receive_event(queue_name):
    """Receive the next message, or return None when the queue is empty."""
    _ensure_queue(queue_name)
    with _lock:
        if not _queues[queue_name]:
            return None
        message = _queues[queue_name].popleft()
        _in_flight[message["receipt_handle"]] = (queue_name, message)
        return {"receipt_handle": message["receipt_handle"], "event": deepcopy(message["event"]), "attempt_count": message["attempt_count"]}


def acknowledge_event(queue_name, receipt_handle):
    """Remove a received message from in-flight tracking after consumer completion."""
    with _lock:
        record = _in_flight.get(receipt_handle)
        if record is None or record[0] != queue_name:
            raise ValueError("Unknown receipt handle for queue")
        del _in_flight[receipt_handle]
        return True


def reject_event(queue_name, receipt_handle, reason):
    """Return a rejected message to its queue; retry/DLQ policy belongs to Member 3."""
    del reason  # preserved in the caller's processing record, owned by Member 3
    with _lock:
        record = _in_flight.get(receipt_handle)
        if record is None or record[0] != queue_name:
            raise ValueError("Unknown receipt handle for queue")
        _, message = _in_flight.pop(receipt_handle)
        message["attempt_count"] += 1
        _queues[queue_name].append(message)
        return True


def get_queue_stats(queue_name=None):
    """Return a snapshot of pending and in-flight local messages for monitoring."""
    with _lock:
        if queue_name is not None:
            if not isinstance(queue_name, str) or not queue_name:
                raise ValueError("queue_name must be a non-empty string")
            if queue_name not in _queues:
                raise KeyError(queue_name)
            names = [queue_name]
        else:
            names = sorted(_queues)
        stats = []
        for name in names:
            in_flight = sum(1 for current_queue, _ in _in_flight.values() if current_queue == name)
            stats.append({"queueName": name, "pendingMessages": len(_queues[name]), "inFlightMessages": in_flight})
        return stats[0] if queue_name is not None else stats
