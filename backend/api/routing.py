from fastapi import APIRouter, Depends

from backend.auth.security import require_roles

from routing.routing_rules import get_routing_rules

router = APIRouter(tags=["routing"], dependencies=[Depends(require_roles("administrator"))])


@router.get("/api/routing/rules")
def routing_rules() -> dict:
    return {"success": True, "message": "Routing rules loaded", "data": get_routing_rules()}
