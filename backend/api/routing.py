from fastapi import APIRouter

from routing.routing_rules import get_routing_rules

router = APIRouter(tags=["routing"])


@router.get("/api/routing/rules")
def routing_rules() -> dict:
    return {"success": True, "message": "Routing rules loaded", "data": get_routing_rules()}
