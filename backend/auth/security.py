"""Password hashing, signed sessions, and FastAPI role dependencies."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from itsdangerous import BadSignature, URLSafeTimedSerializer


@dataclass(frozen=True)
class User:
    id: int
    email: str
    role: str
    assigned_consumer: str | None
    active: bool


def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def _verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, salt, expected = encoded.split("$", 2)
        if algorithm != "scrypt":
            return False
        actual = _hash_password(password, bytes.fromhex(salt)).split("$", 2)[2]
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


class AuthService:
    def __init__(self, repository, secret: str, ttl_seconds: int = 3600):
        if not secret:
            raise ValueError("EVENT_MESH_AUTH_SECRET must be configured")
        self.repository = repository
        self.serializer = URLSafeTimedSerializer(secret, salt="event-mesh-session-v1")
        self.ttl_seconds = ttl_seconds

    def register_producer(self, email: str, password: str) -> User:
        return self._user(self.repository.create_user(email, _hash_password(password), "producer", None))

    def create_user(self, email: str, password: str, role: str, assigned_consumer: str | None = None) -> User:
        return self._user(self.repository.create_user(email, _hash_password(password), role, assigned_consumer))

    def authenticate(self, email: str, password: str) -> User | None:
        record = self.repository.get_user_by_email(email)
        if not record or not record["active"] or not _verify_password(password, record["password_hash"]):
            return None
        return self._user(record)

    def issue_token(self, user: User) -> str:
        now = datetime.now(timezone.utc).timestamp()
        return self.serializer.dumps({"sub": user.id, "iat": now})

    def resolve_token(self, token: str) -> User | None:
        try:
            data = self.serializer.loads(token, max_age=self.ttl_seconds)
            record = self.repository.get_user_by_id(int(data["sub"]))
        except (BadSignature, KeyError, TypeError, ValueError):
            return None
        return self._user(record) if record and record["active"] else None

    @staticmethod
    def _user(record) -> User:
        return User(record["id"], record["email"], record["role"], record["assigned_consumer"], bool(record["active"]))


def get_current_user(request: Request) -> User:
    auth = request.app.state.auth
    token = request.cookies.get("event_mesh_session")
    if not token:
        authorization = request.headers.get("Authorization", "")
        if authorization.lower().startswith("bearer "):
            token = authorization[7:]
    user = auth.resolve_token(token) if token else None
    if user is None:
        raise HTTPException(401, "Authentication required")
    return user


def require_roles(*roles: str):
    def dependency(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(403, "This account does not have permission for this operation")
        return user
    return dependency


CurrentUser = Annotated[User, Depends(get_current_user)]


def enforce_role(user: User, *roles: str) -> None:
    if user.role not in roles:
        raise HTTPException(403, "This account does not have permission for this operation")


def enforce_consumer(user: User, consumer_name: str) -> None:
    if user.role == "administrator":
        return
    if user.role != "consumer" or user.assigned_consumer != consumer_name:
        raise HTTPException(403, "This account is not assigned to that consumer queue")
