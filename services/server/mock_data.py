"""
Mock data generators for chart testing
Provides realistic sample data for all chart endpoints
"""
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any


def generate_time_series_data(window_minutes: int = 60, points: int = 60) -> List[List]:
    """Generate time-series data points"""
    now = datetime.now()
    data = []
    for i in range(points):
        timestamp = (now - timedelta(minutes=window_minutes - (i * window_minutes // points))).isoformat()
        data.append([timestamp, 0])
    return data


def mock_traffic_data(window_minutes: int = 60) -> Dict[str, Any]:
    """Generate mock traffic data with realistic patterns"""
    now = datetime.now()
    points = min(window_minutes, 60)
    
    # Generate multiple series for different traffic types
    series = []
    
    # Aggregate traffic with daily pattern
    agg_data = []
    base_traffic = 5_000_000_000  # 5 Gbps base
    for i in range(points):
        timestamp = (now - timedelta(minutes=window_minutes - (i * window_minutes // points))).isoformat()
        # Add daily pattern (higher during business hours)
        hour = (now - timedelta(minutes=window_minutes - (i * window_minutes // points))).hour
        time_factor = 1.0 + 0.3 * (1 if 9 <= hour <= 17 else 0)
        # Add some randomness
        noise = random.uniform(0.8, 1.2)
        value = base_traffic * time_factor * noise
        agg_data.append([timestamp, value])
    
    series.append({"name": "aggregate", "data": agg_data})
    
    # Add per-interface data
    interfaces = ["GigabitEthernet0/0/1", "GigabitEthernet0/0/2", "TenGigabitEthernet0/1/0"]
    for intf in interfaces:
        intf_data = []
        base = random.uniform(1_000_000_000, 3_000_000_000)
        for i in range(points):
            timestamp = (now - timedelta(minutes=window_minutes - (i * window_minutes // points))).isoformat()
            value = base * random.uniform(0.7, 1.3)
            intf_data.append([timestamp, value])
        series.append({"name": intf, "data": intf_data})
    
    return {"series": series}


def mock_alarms_data(window_minutes: int = 60) -> Dict[str, Any]:
    """Generate mock alarm data by severity"""
    severities = {
        "critical": random.randint(2, 8),
        "warning": random.randint(5, 15),
        "info": random.randint(10, 30)
    }
    return {"bars": severities}


def mock_anomalies_data(window_minutes: int = 60) -> Dict[str, Any]:
    """Generate mock anomaly detection data"""
    now = datetime.now()
    points = min(window_minutes // 5, 30)  # One point every 5 minutes
    
    series = []
    
    # Critical anomalies (rare, high z-score)
    critical_data = []
    for _ in range(random.randint(1, 3)):
        timestamp = (now - timedelta(minutes=random.randint(0, window_minutes))).isoformat()
        z_score = random.uniform(3.5, 5.0)
        critical_data.append([timestamp, z_score])
    series.append({"name": "critical", "data": critical_data})
    
    # Warning anomalies (moderate z-score)
    warning_data = []
    for _ in range(random.randint(3, 8)):
        timestamp = (now - timedelta(minutes=random.randint(0, window_minutes))).isoformat()
        z_score = random.uniform(2.5, 3.5)
        warning_data.append([timestamp, z_score])
    series.append({"name": "warning", "data": warning_data})
    
    # Info anomalies (low z-score)
    info_data = []
    for _ in range(random.randint(5, 15)):
        timestamp = (now - timedelta(minutes=random.randint(0, window_minutes))).isoformat()
        z_score = random.uniform(2.0, 2.5)
        info_data.append([timestamp, z_score])
    series.append({"name": "info", "data": info_data})
    
    return {"series": series}


def mock_latency_data(window_minutes: int = 60) -> Dict[str, Any]:
    """Generate mock latency data"""
    now = datetime.now()
    points = min(window_minutes, 60)
    
    data = []
    base_latency = 25  # 25ms base
    for i in range(points):
        timestamp = (now - timedelta(minutes=window_minutes - (i * window_minutes // points))).isoformat()
        # Add occasional spikes
        spike = random.uniform(1.0, 3.0) if random.random() > 0.9 else 1.0
        value = base_latency * spike * random.uniform(0.9, 1.1)
        data.append([timestamp, value])
    
    return {"series": [{"name": "avg_latency_ms", "data": data}]}


def mock_device_health_data() -> Dict[str, Any]:
    """Generate mock device health data"""
    devices = [
        {"name": "core-router-01", "cpu": random.randint(20, 60), "memory": random.randint(40, 70), "status": "up"},
        {"name": "core-router-02", "cpu": random.randint(15, 55), "memory": random.randint(35, 65), "status": "up"},
        {"name": "edge-switch-01", "cpu": random.randint(10, 40), "memory": random.randint(30, 60), "status": "up"},
        {"name": "edge-switch-02", "cpu": random.randint(12, 45), "memory": random.randint(32, 62), "status": "up"},
        {"name": "dist-switch-01", "cpu": random.randint(25, 70), "memory": random.randint(45, 75), "status": "up"},
    ]
    return {"devices": devices}


def mock_optical_health_data() -> Dict[str, Any]:
    """Generate mock optical health data"""
    interfaces = []
    for i in range(8):
        interfaces.append({
            "interface": f"TenGigabitEthernet0/1/{i}",
            "tx_power": round(random.uniform(-3.0, -1.0), 2),
            "rx_power": round(random.uniform(-8.0, -4.0), 2),
            "temperature": round(random.uniform(35.0, 55.0), 1),
            "status": "ok" if random.random() > 0.1 else "warning"
        })
    return {"interfaces": interfaces}


def mock_flow_top_apps_data() -> Dict[str, Any]:
    """Generate mock top applications data"""
    apps = [
        {"name": "YouTube", "bytes": random.randint(500_000_000, 2_000_000_000)},
        {"name": "Netflix", "bytes": random.randint(400_000_000, 1_800_000_000)},
        {"name": "Zoom", "bytes": random.randint(300_000_000, 1_200_000_000)},
        {"name": "Microsoft Teams", "bytes": random.randint(250_000_000, 1_000_000_000)},
        {"name": "Facebook", "bytes": random.randint(200_000_000, 800_000_000)},
        {"name": "Instagram", "bytes": random.randint(180_000_000, 700_000_000)},
        {"name": "TikTok", "bytes": random.randint(150_000_000, 600_000_000)},
        {"name": "Twitter", "bytes": random.randint(100_000_000, 400_000_000)},
    ]
    # Sort by bytes descending
    apps.sort(key=lambda x: x["bytes"], reverse=True)
    return {"apps": apps[:10]}


def mock_flow_top_asn_data() -> Dict[str, Any]:
    """Generate mock top ASN data"""
    asns = [
        {"asn": 15169, "name": "Google", "bytes": random.randint(800_000_000, 3_000_000_000)},
        {"asn": 16509, "name": "Amazon", "bytes": random.randint(600_000_000, 2_500_000_000)},
        {"asn": 8075, "name": "Microsoft", "bytes": random.randint(500_000_000, 2_000_000_000)},
        {"asn": 32934, "name": "Facebook", "bytes": random.randint(400_000_000, 1_800_000_000)},
        {"asn": 13335, "name": "Cloudflare", "bytes": random.randint(300_000_000, 1_500_000_000)},
        {"asn": 2906, "name": "Netflix", "bytes": random.randint(350_000_000, 1_600_000_000)},
        {"asn": 714, "name": "Apple", "bytes": random.randint(250_000_000, 1_200_000_000)},
        {"asn": 20940, "name": "Akamai", "bytes": random.randint(200_000_000, 1_000_000_000)},
    ]
    asns.sort(key=lambda x: x["bytes"], reverse=True)
    return {"asns": asns[:10]}


def mock_availability_heatmap_data() -> Dict[str, Any]:
    """Generate mock availability heatmap data"""
    now = datetime.now()
    devices = ["core-router-01", "core-router-02", "edge-switch-01", "edge-switch-02", "dist-switch-01"]
    
    data = []
    for device in devices:
        for day in range(7):
            for hour in range(24):
                timestamp = (now - timedelta(days=6-day, hours=23-hour)).isoformat()
                # Most hours are 100% available, occasional dips
                availability = 100.0 if random.random() > 0.05 else random.uniform(95.0, 99.9)
                data.append({
                    "device": device,
                    "timestamp": timestamp,
                    "availability": round(availability, 2)
                })
    
    return {"data": data}


def mock_incidents_timeline_data() -> Dict[str, Any]:
    """Generate mock incidents timeline"""
    now = datetime.now()
    incidents = []
    
    severities = ["critical", "warning", "info"]
    titles = [
        "High CPU on core-router-01",
        "Interface flapping on edge-switch-02",
        "BGP session down",
        "Memory threshold exceeded",
        "Optical power degradation",
        "Packet loss detected",
        "Temperature warning"
    ]
    
    for i in range(random.randint(5, 15)):
        timestamp = (now - timedelta(hours=random.randint(0, 168))).isoformat()  # Last week
        incidents.append({
            "timestamp": timestamp,
            "severity": random.choice(severities),
            "title": random.choice(titles),
            "device": random.choice(["core-router-01", "core-router-02", "edge-switch-01", "edge-switch-02"]),
            "resolved": random.random() > 0.3
        })
    
    # Sort by timestamp descending
    incidents.sort(key=lambda x: x["timestamp"], reverse=True)
    return {"incidents": incidents}
