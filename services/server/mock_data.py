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
    # Format as rows for frontend
    rows = [{"app": a["name"], "bytes": a["bytes"]} for a in apps[:10]]
    return {"rows": rows}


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
    # Format as rows for frontend
    rows = [{"asn": a["asn"], "bytes": a["bytes"], "label": a["name"]} for a in asns[:10]]
    return {"rows": rows}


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
    
    # Format for heatmap matrix: sites x hours
    sites = sorted(list(set(d["device"] for d in data)))
    hours = sorted(list(set(d["timestamp"] for d in data)))
    
    matrix = []
    for site in sites:
        site_row = []
        for hour in hours:
            # Find matching data point
            val = next((d["availability"] for d in data if d["device"] == site and d["timestamp"] == hour), None)
            site_row.append(val)
        matrix.append(site_row)
        
    return {"sites": sites, "hours": hours, "matrix": matrix}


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
    
    # Format as rows
    rows = []
    for inc in incidents:
        rows.append({
            "site": inc["device"],
            "start": inc["timestamp"],
            "end": (datetime.fromisoformat(inc["timestamp"]) + timedelta(minutes=random.randint(15, 120))).isoformat(),
            "severity": inc["severity"],
            "confidence": round(random.uniform(0.7, 0.99), 2)
        })
        
    return {"rows": rows}

def mock_sankey_data(window_minutes: int = 60) -> Dict[str, Any]:
    """Generate mock Sankey diagram data"""
    nodes = set()
    links = []
    
    apps = ["YouTube", "Netflix", "Zoom", "Teams", "Facebook"]
    asns = ["Google", "Amazon", "Microsoft", "Cloudflare", "Akamai"]
    
    for app in apps:
        nodes.add(app)
        # Distribute traffic to ASNs
        for asn in asns:
            nodes.add(asn)
            if random.random() > 0.3:
                value = random.randint(100_000_000, 1_000_000_000)
                links.append({"source": app, "target": asn, "value": value})
                
    return {"nodes": [{"name": n} for n in nodes], "links": links}


def mock_sites_map_data() -> Dict[str, Any]:
    """Generate mock sites map data"""
    # Use standard sites if available, otherwise mock
    sites = [
        {"id": "dallas", "name": "Dallas Core", "lat": 32.7767, "lon": -96.7970, "availability": 100.0, "alarms": {"info": 2}},
        {"id": "austin", "name": "Austin Edge", "lat": 30.2672, "lon": -97.7431, "availability": 99.8, "alarms": {"warning": 1}},
        {"id": "houston", "name": "Houston Agg", "lat": 29.7604, "lon": -95.3698, "availability": 98.5, "alarms": {"critical": 1}},
        {"id": "sanantonio", "name": "San Antonio", "lat": 29.4241, "lon": -98.4936, "availability": 100.0, "alarms": {}},
    ]
    
    links = [
        {"id": "link1", "a": {"lat": 32.7767, "lon": -96.7970}, "b": {"lat": 30.2672, "lon": -97.7431}, "capacity_mbps": 10000, "util_pct": 45.2},
        {"id": "link2", "a": {"lat": 32.7767, "lon": -96.7970}, "b": {"lat": 29.7604, "lon": -95.3698}, "capacity_mbps": 10000, "util_pct": 62.8},
        {"id": "link3", "a": {"lat": 30.2672, "lon": -97.7431}, "b": {"lat": 29.4241, "lon": -98.4936}, "capacity_mbps": 1000, "util_pct": 28.5},
    ]
    
    return {"sites": sites, "links": links}


def mock_bgp_sessions_data() -> Dict[str, Any]:
    """Generate mock BGP session data"""
    devices = ["dallas-core-01", "dallas-core-02", "austin-edge-01", "houston-agg-01"]
    rows = []
    
    for dev in devices:
        up = random.randint(1, 4)
        down = 1 if random.random() > 0.8 else 0
        rows.append({"device": dev, "up": up, "down": down})
        
    return {"rows": rows}


def mock_interfaces_top_data(limit: int = 10) -> Dict[str, Any]:
    """Generate mock top interfaces data"""
    interfaces = [
        "dallas-core-01 ge-0/0/0", "dallas-core-01 ge-0/0/1",
        "austin-edge-01 ge-0/0/0", "austin-edge-01 ge-0/0/2",
        "houston-agg-01 te-0/1/0", "houston-agg-01 te-0/1/1",
        "sanantonio-edge-01 ge-0/0/0", "sanantonio-edge-01 ge-0/0/1"
    ]
    rows = []
    for iface in interfaces:
        # Random traffic between 100 Mbps and 8 Gbps
        avg_bps = random.uniform(100_000_000, 8_000_000_000)
        rows.append({"iface": iface, "avg_bps": avg_bps})
    
    rows.sort(key=lambda x: x["avg_bps"], reverse=True)
    return {"rows": rows[:limit]}


def mock_errors_discards_data(limit: int = 10) -> Dict[str, Any]:
    """Generate mock errors and discards data"""
    interfaces = [
        "dallas-core-01 ge-0/0/5", "austin-edge-01 ge-0/0/3",
        "houston-agg-01 ge-0/1/0", "tower5-ap-01 wlan0"
    ]
    rows = []
    for iface in interfaces:
        # Random errors/discards
        err_disc = random.uniform(0.1, 50.0)
        rows.append({"iface": iface, "err_disc": err_disc})
    
    rows.sort(key=lambda x: x["err_disc"], reverse=True)
    return {"rows": rows[:limit]}


def mock_availability_data() -> Dict[str, Any]:
    """Generate mock availability data"""
    targets = ["8.8.8.8", "1.1.1.1", "192.168.1.1", "10.0.0.1", "gateway"]
    rows = []
    for target in targets:
        # Mostly 100%, some slightly less
        up_pct = 100.0 if random.random() > 0.2 else random.uniform(98.0, 99.9)
        rows.append({"target": target, "up_pct": up_pct})
    
    return {"rows": rows}

