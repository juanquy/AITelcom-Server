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

def test_health_summary(client: TestClient):
    response = client.get("/health/summary")
    assert response.status_code == 200
    data = response.json()
    assert "db" in data
    assert data["db"]["ok"] is True
