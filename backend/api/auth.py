"""Registration, login, logout, and current-account endpoints."""

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field

router = APIRouter(prefix="/api/auth", tags=["authentication"])


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=256)


@router.post("/register", status_code=201)
def register(data: Credentials, request: Request):
    try:
        user = request.app.state.auth.register_producer(str(data.email), data.password)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    response = {"success": True, "data": {"id": user.id, "email": user.email, "role": user.role}}
    return response


@router.post("/login")
def login(data: Credentials, request: Request, response: Response):
    user = request.app.state.auth.authenticate(str(data.email), data.password)
    if user is None:
        raise HTTPException(401, "Email or password is incorrect")
    token = request.app.state.auth.issue_token(user)
    response.set_cookie("event_mesh_session", token, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https" or request.app.state.settings.environment != "local",
                        max_age=request.app.state.auth.ttl_seconds,
                        path="/")
    return {"success": True, "data": {"id": user.id, "email": user.email, "role": user.role,
                                        "assigned_consumer": user.assigned_consumer}}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("event_mesh_session", path="/")
    return {"success": True, "message": "Logged out"}


@router.get("/me")
def me(request: Request):
    user = request.state.user
    return {"success": True, "data": {"id": user.id, "email": user.email, "role": user.role,
                                       "assigned_consumer": user.assigned_consumer}}
