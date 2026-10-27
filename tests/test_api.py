import pytest
from fastapi.testclient import TestClient

def test_healthz(client: TestClient):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_metrics_endpoint(client: TestClient):
    response = client.get("/metrics")
    assert response.status_code == 200
    # Should contain some prometheus output
    assert "process_cpu_seconds_total" in response.text

def test_health_summary(client: TestClient, session_cookie):
    """Needs a session: the payload includes database error text, so it is not for
    anonymous callers. Probes use /healthz and Prometheus scrapes /metrics."""
    assert client.get("/health/summary").status_code == 401

    client.cookies.set("session", session_cookie(auth_user="boss", auth_role="admin"))
    response = client.get("/health/summary")
    assert response.status_code == 200
    data = response.json()
    assert "db" in data
    assert data["db"]["ok"] is True


def test_plan_request_is_audited(client, session_cookie, monkeypatch):
    """A remediation plan has to leave an audit trail.

    Regression: the handler referenced a `request` object it never received, so
    the identity lookup raised NameError, a blanket except swallowed it, and
    plan_requested was never written - the audit table had zero rows for it.
    """
    import server.db as db

    class FakeUser:
        id = 4242

    recorded = []
    monkeypatch.setattr(db, "get_user_by_id", lambda uid: FakeUser())
    monkeypatch.setattr(db, "log_audit",
                        lambda uid, action, target=None, metadata=None:
                        recorded.append((uid, action, target, metadata)))

    client.cookies.set("session",
                       session_cookie(auth_user="boss", auth_role="admin", user_id=4242))
    r = client.post("/actions/plan",
                    json={"intent": "raise link margin on core1", "dry_run": True})
    assert r.status_code == 200, r.text
    assert "plan" in r.json()
    assert recorded == [(4242, "plan_requested", "raise link margin on core1",
                         {"dry_run": True})], recorded
