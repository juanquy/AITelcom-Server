import pytest
from datetime import datetime, timedelta
from server.correlation import correlate
from server.integrations.zabbix import ZabbixEvent
from server.integrations.sandvine import SandvineMetric

def test_correlate_basic():
    now = datetime.now()
    # 2 events from same site
    events = [
        ZabbixEvent(device_id="router1", problem="Link Down", severity="high", status="problem", ts=now),
        ZabbixEvent(device_id="router2", problem="BGP Flap", severity="average", status="problem", ts=now),
    ]
    # Metrics showing high loss
    metrics = [
        SandvineMetric(device_id="router1", ts=now, traffic_bps=1000, latency_ms=20, packet_loss=10.0),
    ]
    site_map = {"router1": "site-A", "router2": "site-A"}
    
    incidents = correlate(events, metrics, site_map, window_sec=60)
    
    assert len(incidents) == 1
    inc = incidents[0]
    assert inc.site_id == "site-A"
    assert "router1" in inc.devices
    assert "router2" in inc.devices
    assert inc.metrics_summary["high_loss_samples"] == 1
    assert inc.confidence > 0.5

def test_correlate_no_match():
    now = datetime.now()
    events = [ZabbixEvent(device_id="router1", problem="Link Down", severity="high", status="problem", ts=now)]
    metrics = []
    site_map = {"router1": "site-A", "router2": "site-B"}
    
    # Should still create incident from events
    incidents = correlate(events, metrics, site_map)
    assert len(incidents) == 1
    assert incidents[0].site_id == "site-A"
