"""Configurable local routing rules."""

from copy import deepcopy
from threading import RLock


def _matches(event, conditions):
    for path, expected in conditions.items():
        value = event
        for part in path.split("."):
            if not isinstance(value, dict) or part not in value:
                return False
            value = value[part]
        if value != expected:
            return False
    return True


_DEFAULT_ROUTING_RULES = [
    {"conditions": {"eventType": "OrderCreated"}, "destination": "order_processing_queue"},
    {"conditions": {"eventType": "PaymentCompleted"}, "destination": "delivery_queue"},
    {"conditions": {"eventType": "PaymentFailed"}, "destination": "notification_queue"},
    {"conditions": {"eventType": "OrderCancelled"}, "destination": "cancellation_queue"},
]
_active_rules = deepcopy(_DEFAULT_ROUTING_RULES)
_rules_lock = RLock()


def configure_routing_rules(rules):
    """Replace active rules after validating their basic structure.

    Conditions support dotted paths into event dictionaries. An empty list is
    allowed to make unmatched-event behavior explicit in local deployments.
    """
    if not isinstance(rules, (list, tuple)):
        raise ValueError("rules must be a list or tuple")
    candidate = deepcopy(list(rules))
    for index, rule in enumerate(candidate):
        if not isinstance(rule, dict):
            raise ValueError(f"rule {index} must be a dictionary")
        conditions = rule.get("conditions")
        destination = rule.get("destination")
        if not isinstance(conditions, dict) or not conditions:
            raise ValueError(f"rule {index} conditions must be a non-empty dictionary")
        if not isinstance(destination, str) or not destination.strip():
            raise ValueError(f"rule {index} destination must be a non-empty string")
        for path in conditions:
            if not isinstance(path, str) or not path or any(not part for part in path.split(".")):
                raise ValueError(f"rule {index} contains an invalid condition path")
    with _rules_lock:
        _active_rules[:] = candidate


def reset_routing_rules():
    """Restore the initial routing rules."""
    with _rules_lock:
        _active_rules[:] = deepcopy(_DEFAULT_ROUTING_RULES)


def matching_destinations(event, rules=None):
    """Return all destinations whose dotted-path conditions match event."""
    if rules is None:
        with _rules_lock:
            selected = deepcopy(_active_rules)
    else:
        selected = rules
    return [rule["destination"] for rule in selected if _matches(event, rule["conditions"])]


def get_routing_rules():
    """Return a defensive copy of the currently active rules."""
    with _rules_lock:
        return deepcopy(_active_rules)
