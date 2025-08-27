import os
from fastapi import Request, HTTPException


ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
USER_USERNAME = os.getenv("USER_USERNAME", "user")
USER_PASSWORD = os.getenv("USER_PASSWORD", "user123")


def login_user(request: Request, username: str, password: str) -> str:
    role = ""
    if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
        role = "admin"
    elif username == USER_USERNAME and password == USER_PASSWORD:
        role = "user"
    else:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    request.session["auth_user"] = username
    request.session["auth_role"] = role
    return role


def logout_user(request: Request) -> None:
    request.session.pop("auth_user", None)
    request.session.pop("auth_role", None)


def require_admin(request: Request) -> None:
    role = request.session.get("auth_role")
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")


def is_admin(request: Request) -> bool:
    return request.session.get("auth_role") == "admin"

