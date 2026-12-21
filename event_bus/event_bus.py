"""Entry point for publishing already validated events to the local bus."""

from routing.router import route_event


def publish_event(event):
    """Pass an already validated event to configured routing rules."""
    return route_event(event)
