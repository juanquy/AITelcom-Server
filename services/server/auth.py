import os
import secrets
import logging
from fastapi import Request, HTTPException
from datetime import datetime, timedelta
from typing import Dict

from .db import get_user_by_username, verify_password, update_user_last_login


logger = logging.getLogger(__name__)


# ADMIN_USERNAME / ADMIN_PASSWORD are NOT login credentials. They are read once,
# only when no local account holds a usable password, to seed the database on a
# first run. Reading them on every login (the previous behaviour, defaulting to
# admin/admin123) was a permanent backdoor: deactivating a database user did not
# revoke access, and the shipped defaults were guessable.

_dummy_hash_cache: str | None = None


def _dummy_hash() -> str:
    """Bcrypt hash used to equalize timing for unknown/deactivated users."""
    global _dummy_hash_cache
    if _dummy_hash_cache is None:
        from .db import hash_password
        _dummy_hash_cache = hash_password(secrets.token_urlsafe(24))
    return _dummy_hash_cache


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def bootstrap_admin_password() -> Dict[str, object]:
    """Seed a local admin password the first time, when none exists.

    Never overwrites an existing password hash unless ADMIN_PASSWORD_RESET=1 is
    set alongside ADMIN_PASSWORD. To rotate an established password, use:
      python -m server.cli set-password <username>
    """
    from .db import create_user, get_engine, update_user, UserModel
    from sqlalchemy.orm import Session

    username = os.getenv("ADMIN_USERNAME", "admin")

    engine = get_engine()
    with Session(engine) as s:
        seeded = s.query(UserModel).filter(
            UserModel.provider == "local",
            UserModel.password_hash.isnot(None),
        ).count()
        existing = s.query(UserModel).filter(UserModel.username == username).first()

    if seeded:
        # A database that already has a password deliberately ignores
        # ADMIN_PASSWORD, which makes "I set the variable and it did nothing" look
        # like a broken login. ADMIN_PASSWORD_RESET=1 opts in to an explicit
        # override for a local dev database or break-glass recovery, and says so
        # in the log and the audit trail every time it fires.
        if _truthy(os.getenv("ADMIN_PASSWORD_RESET")):
            reset = os.getenv("ADMIN_PASSWORD", "")
            if reset and existing:
                update_user(existing.id, password=reset)
                logger.warning(
                    "ADMIN_PASSWORD_RESET=1 overwrote the password for %r from the "
                    "environment. Unset ADMIN_PASSWORD_RESET and ADMIN_PASSWORD once "
                    "the dev login works.", username)
                try:
                    from .db import log_audit
                    log_audit(existing.id, "password_reset_via_env", target=username)
                except Exception:
                    logger.warning("could not audit env password reset", exc_info=True)
                return {"status": "reset", "action": f"reset password for {username!r}"}
            logger.warning(
                "ADMIN_PASSWORD_RESET=1 was set but %s, so no password was changed",
                "ADMIN_PASSWORD is empty" if not reset else f"user {username!r} does not exist")
        return {"status": "skipped", "reason": "a local account already has a password"}

    password = os.getenv("ADMIN_PASSWORD", "") or secrets.token_urlsafe(24)
    if existing:
        update_user(existing.id, password=password)
        action = f"set password for existing local user {username!r}"
    else:
        create_user(username=username, password=password, email=None, role="admin")
        action = f"created local admin user {username!r}"

    # Written to a file rather than the log: logs have been committed to this
    # repo before, and a password in server.log would repeat that mistake.
    path = os.path.join(os.getcwd(), "data", "admin-initial-password.txt")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(f"{username}\n{password}\n")
        logger.warning(
            "First-run admin bootstrap: %s. Initial password written to %s "
            "(mode 0600) - sign in, change it, then delete that file.", action, path,
        )
        return {"status": "bootstrapped", "action": action, "path": path}
    except OSError:
        logger.warning(
            "First-run admin bootstrap: %s. Could not write the initial password "
            "to disk; set ADMIN_PASSWORD and restart. Action: %s", action, action,
        )
        return {"status": "bootstrapped", "action": action, "path": None}


def login_user(request: Request, username: str, password: str) -> str:
    """Authenticate a user against the database. There is no env-var fallback."""
    user = get_user_by_username(username)

    if not user or not user.is_active or not user.password_hash:
        # Unknown, deactivated or SSO-only account. Burn a bcrypt round so a
        # missing user is not detectable by response time, then answer exactly
        # as we would for a wrong password.
        verify_password(password or "", _dummy_hash())
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Rebuild the session on successful auth so a session id handed out before
    # login cannot be reused by an attacker (session fixation).
    request.session.clear()
    request.session["auth_user"] = user.username or user.subject
    request.session["auth_role"] = user.role
    request.session["auth_provider"] = user.provider
    request.session["user_id"] = user.id
    update_user_last_login(user.id)
    return user.role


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
