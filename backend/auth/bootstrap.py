"""Create the first Administrator from environment variables, if absent."""

import os

from backend.auth.security import AuthService
from backend.database import Database, SQLiteRepository


def main():
    email, password, secret = (os.getenv("EVENT_MESH_ADMIN_EMAIL"),
                               os.getenv("EVENT_MESH_ADMIN_PASSWORD"),
                               os.getenv("EVENT_MESH_AUTH_SECRET"))
    if not all((email, password, secret)):
        raise SystemExit("Set EVENT_MESH_ADMIN_EMAIL, EVENT_MESH_ADMIN_PASSWORD, and EVENT_MESH_AUTH_SECRET")
    if len(password) < 12:
        raise SystemExit("EVENT_MESH_ADMIN_PASSWORD must contain at least 12 characters")
    service = AuthService(SQLiteRepository(Database()), secret)
    if service.repository.get_user_by_email(email):
        raise SystemExit("An account with that email already exists")
    user = service.create_user(email, password, "administrator")
    print(f"Administrator created: {user.email} (id={user.id})")


if __name__ == "__main__":
    main()
