"""The audit trail has to survive contact with a real database.

Six call sites called log_audit(..., metadata=...) while the signature is
log_audit(user_id, action, target=None, meta=None). Every call raised TypeError
straight into a bare `except Exception: pass`, so the request succeeded and
nothing was recorded. The shipped data/app.db showed exactly that: login and
logout rows only, and zero rows for plan_requested, role_change, approve_action
or retry_action - the events that matter most for a change-approval trail.

These assert rows through the engine the app actually uses, so a signature
mismatch can no longer hide behind a mock that matched the wrong keyword.
"""
import pytest
from sqlalchemy import text

from server import db as dbm


def _user(username, role="admin"):
    return dbm.create_user(username=username, password="seed-password-123", role=role)


@pytest.fixture
def audit_rows(client):
    """Read audit rows back from the engine the app is writing to."""
    def _rows(action=None):
        with dbm.get_engine().connect() as c:
            rows = c.execute(text(
                "select user_id, action, target, meta from audit_events order by id"
            )).fetchall()
        return [r for r in rows if action is None or r[1] == action]
    return _rows


def test_plan_request_reaches_the_database(client, session_cookie, audit_rows):
    actor = _user("planner")
    client.cookies.set("session", session_cookie(auth_user="planner",
                                                auth_role="admin", user_id=actor.id))
    r = client.post("/actions/plan",
                    json={"intent": "raise link margin on core1", "dry_run": True})
    assert r.status_code == 200, r.text
    assert "plan" in r.json()

    rows = audit_rows("plan_requested")
    assert [(x[0], x[2]) for x in rows] == [(actor.id, "raise link margin on core1")]
    assert '"dry_run": true' in (rows[0][3] or "").lower().replace("'", '"')


def test_role_change_is_audited_against_the_acting_admin(client, session_cookie, audit_rows):
    """Attribution comes from the session's user_id, so the row names who did it."""
    actor = _user("boss")
    target = _user("operator", role="user")
    client.cookies.set("session", session_cookie(auth_user="boss", auth_role="admin",
                                                user_id=actor.id))
    r = client.post("/admin/users/role", data={"user_id": target.id, "role": "admin"},
                    follow_redirects=False)
    assert r.status_code == 303, r.text

    rows = audit_rows("role_change")
    assert rows, "role_change was not written at all"
    assert rows[-1][0] == actor.id, rows
    assert rows[-1][2] == str(target.id), rows
    assert dbm.get_user_by_id(target.id).role == "admin"


def test_role_change_rejects_an_unknown_role(client, session_cookie):
    actor = _user("boss2")
    target = _user("operator2", role="user")
    client.cookies.set("session", session_cookie(auth_user="boss2", auth_role="admin",
                                                user_id=actor.id))
    r = client.post("/admin/users/role", data={"user_id": target.id, "role": "superuser"})
    assert r.status_code == 400, r.text
    assert dbm.get_user_by_id(target.id).role == "user"


def test_preferences_update_is_audited(client, session_cookie, audit_rows):
    actor = _user("prefsy")
    client.cookies.set("session", session_cookie(auth_user="prefsy", auth_role="admin",
                                                user_id=actor.id))
    r = client.put("/me/preferences", json={"theme": "dark"})
    assert r.status_code == 200, r.text
    rows = audit_rows("prefs_update")
    assert rows and rows[-1][0] == actor.id, rows


def test_audit_helper_rejects_unknown_keywords():
    """Guards the exact mistake that silenced the trail: a typo'd kwarg must raise
    loudly rather than be swallowed at a call site."""
    with pytest.raises(TypeError):
        dbm.log_audit(1, "probe", metadata={"typo": True})
