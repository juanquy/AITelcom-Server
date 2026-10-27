"""Authorization gates.

These pin the default-deny behaviour: 48 of the app's 77 routes were reachable
anonymously, including GET /api/devices (plaintext device credentials) and the
settings forms, which an unset ADMIN_UI_TOKEN left wide open.
"""

import os

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

USER = dict(auth_user="someone", auth_role="user", auth_provider="local")
ADMIN = dict(auth_user="boss", auth_role="admin", auth_provider="local")

# A representative sample, not the whole surface: the gate is one catch-all
# middleware, so one entry per shape (API JSON, HTML page, WebSocket) is enough
# to catch it regressing.
PROTECTED_API = [
    ("/api/devices", "get"),        # returned device credentials
    ("/api/devices", "post"),       # overwrote the device inventory
    ("/debug/config", "get"),       # effective configuration
    ("/api/vendor-devices", "get"),
    ("/api/zabbix/history", "get"),
    ("/me/preferences", "get"),
    ("/me/audit", "get"),
    ("/charts/traffic", "get"),
    ("/actions/pending", "get"),
    ("/health/summary", "get"),
]

PUBLIC = ["/healthz", "/metrics", "/login"]


@pytest.mark.parametrize("path,method", PROTECTED_API)
def test_anonymous_api_call_is_401(client, path, method):
    r = getattr(client, method)(path)
    assert r.status_code == 401, f"{method.upper()} {path} -> {r.status_code}"
    assert r.json().get("detail") == "Authentication required"


def test_anonymous_page_redirects_to_login(client):
    r = client.get("/overview", headers={"accept": "text/html"}, follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"].startswith("/login")


@pytest.mark.parametrize("path", PUBLIC)
def test_public_paths_stay_reachable(client, path):
    # Reachable means "not denied by the gate"; /login's own status varies.
    assert client.get(path).status_code != 401


def test_anonymous_websocket_is_refused(client):
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/chat") as ws:
            ws.send_json({"input": "hello"})
    assert exc.value.code == 1008


def test_websocket_handshake_allowed_for_a_session(client, session_cookie):
    """The gate must not lock the console out of its own socket."""
    client.cookies.set("session", session_cookie(**USER))
    with client.websocket_connect("/ws/chat") as ws:
        ws.close()


def test_device_credentials_not_readable_by_a_normal_user(client, session_cookie):
    client.cookies.set("session", session_cookie(**USER))
    assert client.get("/api/devices").status_code == 403


def test_debug_config_requires_admin(client, session_cookie):
    client.cookies.set("session", session_cookie(**USER))
    assert client.get("/debug/config").status_code == 403

    client.cookies.clear()  # httpx would otherwise send both cookies
    client.cookies.set("session", session_cookie(**ADMIN))
    assert client.get("/debug/config").status_code == 200


def test_settings_form_needs_an_admin_session(client, session_cookie):
    """The hole: with ADMIN_UI_TOKEN unset these routes accepted anyone."""
    client.cookies.set("session", session_cookie(**USER))
    assert client.post("/ui/save", data={"admin_token": ""},
                       follow_redirects=False).status_code == 403
    assert client.post("/ui/reset", data={"admin_token": ""},
                       follow_redirects=False).status_code == 403


def test_admin_token_cannot_stand_in_for_a_session(client, session_cookie):
    """A known ADMIN_UI_TOKEN alone must not authorise anything."""
    os.environ["ADMIN_UI_TOKEN"] = "leaked-value-from-the-old-manifest"
    try:
        # No session at all, only the token: the gate denies it.
        assert client.post("/ui/reset",
                           data={"admin_token": "leaked-value-from-the-old-manifest"},
                           follow_redirects=False).status_code == 401
        # A logged-in non-admin holding the right token is still not an admin.
        client.cookies.set("session", session_cookie(**USER))
        assert client.post("/ui/reset",
                           data={"admin_token": "leaked-value-from-the-old-manifest"},
                           follow_redirects=False).status_code == 403
    finally:
        del os.environ["ADMIN_UI_TOKEN"]


def test_ingest_fails_closed_without_a_token(client):
    """Unconfigured ingest used to accept anything; fake telemetry drives
    correlation and remediation, so an unauthenticated feed is not acceptable."""
    if os.getenv("SANDVINE_INGEST_TOKEN") or os.getenv("FLOW_INGEST_TOKEN"):
        pytest.skip("an ingest token is configured in this environment")
    # metrics arrives as a query param because the handler declares it as a plain
    # str/Any - see the note on that signature; validation runs before the token
    # check, so the request has to be well-formed to reach it.
    r = client.post("/ingest/sandvine", params={"metrics": "1"})
    assert r.status_code == 500
    assert "not configured" in r.json().get("detail", "").lower()


def test_ingest_rejects_a_wrong_token(client):
    os.environ["SANDVINE_INGEST_TOKEN"] = "test-ingest-token"
    try:
        r = client.post("/ingest/sandvine", params={"metrics": "1"},
                        headers={"x-token": "wrong-token"})
        assert r.status_code == 401
    finally:
        del os.environ["SANDVINE_INGEST_TOKEN"]


def test_machine_endpoints_are_public_but_token_gated(client):
    """Ingest stays reachable without a session, but never without a token."""
    assert client.get("/healthz").status_code == 200
    r = client.post("/ingest/sandvine", params={"metrics": "1"})
    # Rejected by its own token check (401) or the missing-token guard (500),
    # never by the session gate - that would break the collector.
    assert r.json().get("detail") != "Authentication required"
