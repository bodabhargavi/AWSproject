"""Administrator-only user creation and role assignment."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field

from backend.auth.security import require_roles

router = APIRouter(prefix="/api/admin/users", tags=["administration"],
                   dependencies=[Depends(require_roles("administrator"))])


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=256)
    role: str
    assigned_consumer: str | None = None


class UserUpdate(BaseModel):
    role: str
    assigned_consumer: str | None = None
    active: bool = True


@router.get("")
def list_users(request: Request):
    return {"success": True, "data": request.app.state.services.repository.list_users()}


@router.post("", status_code=201)
def create_user(data: UserCreate, request: Request):
    if data.role == "consumer":
        from backend.runtime import resolve_consumer
        consumer = resolve_consumer(request.app.state.services, data.assigned_consumer or "")
        if consumer is None:
            raise HTTPException(422, "assigned_consumer must identify a registered consumer")
        data.assigned_consumer = consumer.consumer_name
    try:
        user = request.app.state.auth.create_user(str(data.email), data.password, data.role, data.assigned_consumer)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"success": True, "data": {key: user.__dict__[key] for key in user.__dict__}}


@router.patch("/{user_id}")
def update_user(user_id: int, data: UserUpdate, request: Request):
    if data.role == "consumer":
        from backend.runtime import resolve_consumer
        consumer = resolve_consumer(request.app.state.services, data.assigned_consumer or "")
        if consumer is None:
            raise HTTPException(422, "assigned_consumer must identify a registered consumer")
        data.assigned_consumer = consumer.consumer_name
    try:
        changed = request.app.state.services.repository.update_user(
            user_id, role=data.role, assigned_consumer=data.assigned_consumer, active=data.active)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not changed:
        raise HTTPException(404, "User not found")
    return {"success": True, "message": "User updated"}
