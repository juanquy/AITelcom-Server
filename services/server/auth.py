import os
from fastapi import Request, HTTPException
from datetime import datetime, timedelta
from typing import Dict

from .db import get_user_by_username, verify_password, update_user_last_login


# Keep env vars as fallback for initial setup only
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
USER_USERNAME = os.getenv("USER_USERNAME", "user")
USER_PASSWORD = os.getenv("USER_PASSWORD", "user123")


def login_user(request: Request, username: str, password: str) -> str:
    """Authenticate user against database."""
    user = get_user_by_username(username)
    
    if user and user.is_active:
        # Database user - verify password hash
        if user.password_hash and verify_password(password, user.password_hash):
            request.session["auth_user"] = user.username or user.subject
            request.session["auth_role"] = user.role
            request.session["auth_provider"] = user.provider
            request.session["user_id"] = user.id
            update_user_last_login(user.id)
            return user.role
    
    # Fallback to env vars for backward compatibility (will be removed after migration)
    if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
        request.session["auth_user"] = username
        request.session["auth_role"] = "admin"
        request.session["auth_provider"] = "local"
        return "admin"
    elif username == USER_USERNAME and password == USER_PASSWORD:
        request.session["auth_user"] = username
        request.session["auth_role"] = "user"
        request.session["auth_provider"] = "local"
        return "user"
    
    raise HTTPException(status_code=401, detail="Invalid credentials")


def logout_user(request: Request) -> None:
    request.session.pop("auth_user", None)
    request.session.pop("auth_role", None)
    request.session.pop("auth_provider", None)
    request.session.pop("user_id", None)


def require_admin(request: Request) -> None:
    role = request.session.get("auth_role")
    if role != "admin":
        raise HTTPException(status_code=403, detail="Admin privileges required")


def require_auth(request: Request) -> None:
    """Require user to be authenticated. Raises 401 if not logged in."""
    user = request.session.get("auth_user")
    if not user:
        from fastapi.responses import RedirectResponse
        raise HTTPException(status_code=401, detail="Authentication required")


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
