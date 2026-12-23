from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from backend.validation import ContractValidationError
from backend.auth.security import enforce_role

router = APIRouter(tags=["events"])


@router.post("/api/events")
def publish_event(payload: dict[str, Any], request: Request) -> dict:
    enforce_role(request.state.user, "producer", "administrator")
    event = None
    try:
        event = request.app.state.producer.create_event(payload)
        publication = request.app.state.producer.publish_event(event)
    except ContractValidationError as exc:
        if event is not None and request.state.user.role == "producer":
            request.app.state.services.repository.assign_event_owner(event["eventId"], request.state.user.id)
        raise HTTPException(status_code=422, detail={"success": False, "message": str(exc),
                             "error": {"code": exc.code, "details": exc.errors}}) from exc
    except (TypeError, ValueError) as exc:
        if event is not None and request.state.user.role == "producer":
            request.app.state.services.repository.assign_event_owner(event["eventId"], request.state.user.id)
        raise HTTPException(status_code=422, detail={"success": False, "message": str(exc),
                             "error": {"code": "INVALID_EVENT", "details": [str(exc)]}}) from exc
    routed = publication if isinstance(publication, dict) else None
    if request.state.user.role == "producer":
        repository = request.app.state.services.repository
        if routed and routed.get("status") == "DUPLICATE" and not repository.owns_event(event["eventId"], request.state.user.id):
            raise HTTPException(409, "This event ID is already associated with another account")
        repository.assign_event_owner(event["eventId"], request.state.user.id)
    success = routed is None or bool(routed.get("success"))
    body = {"success": success, "message": "Event published" if success else "Event routing failed",
            "data": {"event": event, "publication": routed}}
    return body if success else JSONResponse(status_code=502, content=body)


@router.get("/api/events")
def list_events(request: Request) -> dict:
    enforce_role(request.state.user, "producer", "administrator")
    repository = request.app.state.producer.event_repository
    if repository is None:
        rows = []
    elif hasattr(repository, "list_events"):
        rows = repository.list_events()
    elif hasattr(repository, "list_archive"):
        import json
        rows = [json.loads(record.payload) for record in repository.list_archive()]
    else:
        rows = []
    if request.state.user.role == "producer":
        owned = request.app.state.services.repository.owned_event_ids(request.state.user.id)
        rows = [event for event in rows if event.get("eventId") in owned]
    return {"success": True, "message": "Events loaded", "data": rows}


@router.get("/api/validation-logs")
def validation_logs(request: Request) -> dict:
    enforce_role(request.state.user, "producer", "administrator")
    repository = request.app.state.producer.event_repository
    if repository is None:
        rows = []
    elif hasattr(repository, "list_validation_logs"):
        rows = repository.list_validation_logs()
    else:
        rows = list(getattr(repository, "validation_logs", []))
    if request.state.user.role == "producer":
        owned = request.app.state.services.repository.owned_event_ids(request.state.user.id)
        rows = [row for row in rows if row.get("event_id") in owned]
    return {"success": True, "message": "Validation logs loaded", "data": rows}


@router.get("/api/events/{event_id}")
def get_event(event_id: str, request: Request) -> dict:
    enforce_role(request.state.user, "producer", "administrator")
    if request.state.user.role == "producer" and not request.app.state.services.repository.owns_event(event_id, request.state.user.id):
        raise HTTPException(404, "Event not found")
    repository = request.app.state.producer.event_repository
    event = repository.get(event_id) if repository is not None and hasattr(repository, "get") else None
    if event is None and repository is not None and hasattr(repository, "get_archive"):
        record = repository.get_archive(event_id)
        if record is not None:
            import json
            event = json.loads(record.payload)
    if event is None:
        raise HTTPException(404, "Event not found")
    return {"success": True, "message": "Event loaded", "data": event}
