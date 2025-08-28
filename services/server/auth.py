import os
from fastapi import Request, HTTPException
from datetime import datetime, timedelta
from typing import Dict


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


# --- Simple login rate limiting/backoff (in-memory) ---
_attempts: Dict[str, Dict[str, object]] = {}
_WINDOW = timedelta(minutes=5)
_THRESHOLD = 5
_BLOCK_FOR = timedelta(minutes=5)


def _id_from_request(request: Request, username: str) -> str:
    ip = getattr(request.client, "host", "unknown") if request.client else "unknown"
    return f"{username}:{ip}" if username else ip


def check_login_backoff(request: Request, username: str) -> None:
    now = datetime.now().astimezone()
    key = _id_from_request(request, username)
    info = _attempts.get(key)
    if info and (until := info.get("blocked_until")):
        if isinstance(until, datetime) and until > now:
            secs = int((until - now).total_seconds())
            raise HTTPException(status_code=429, detail=f"Too many attempts. Try again in {secs}s")
        else:
            # unblock
            info.pop("blocked_until", None)
            info["count"] = 0


def record_login_failure(request: Request, username: str) -> None:
    now = datetime.now().astimezone()
    key = _id_from_request(request, username)
    info = _attempts.get(key) or {"first": now, "count": 0}
    first: datetime = info.get("first", now)  # type: ignore
    count: int = int(info.get("count", 0))
    # Reset window if expired
    if now - first > _WINDOW:
        first = now
        count = 0
    count += 1
    info.update({"first": first, "count": count})
    # Block if threshold exceeded
    if count >= _THRESHOLD:
        info["blocked_until"] = now + _BLOCK_FOR
    _attempts[key] = info


def record_login_success(request: Request, username: str) -> None:
    key = _id_from_request(request, username)
    if key in _attempts:
        _attempts.pop(key, None)
