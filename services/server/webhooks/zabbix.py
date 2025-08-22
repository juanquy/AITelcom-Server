from datetime import datetime
from typing import Any, List

from ..integrations.zabbix import ZabbixEvent
from ..settings import ZabbixMapping


def parse_payload(payload: Any, mapping: ZabbixMapping | None = None) -> List[ZabbixEvent]:
    events: List[ZabbixEvent] = []
    if isinstance(payload, dict) and "events" in payload and isinstance(payload["events"], list):
        for ev in payload["events"]:
            events.append(_map_single(ev, mapping))
        return events
    # Single event fallback
    if isinstance(payload, dict):
        events.append(_map_single(payload, mapping))
    return events


def _map_single(d: Any, mapping: ZabbixMapping | None) -> ZabbixEvent:
    # Tries common Zabbix fields, falls back to generic keys
    m = mapping or ZabbixMapping()
    device_id = (
        d.get(m.device_id)
        or d.get("device_id")
        or d.get("host")
        or d.get("hostname")
        or d.get("host_name")
        or "unknown"
    )
    problem = d.get(m.problem) or d.get("problem") or d.get("name") or d.get("event_name") or "unknown"
    severity = str(d.get(m.severity) or d.get("severity") or d.get("priority") or "info")
    status = str(d.get(m.status) or d.get("status") or d.get("event_status") or "problem")

    # Parse timestamp: accept iso8601 or separate date/time
    ts = None
    if d.get(m.ts) or d.get("ts"):
        try:
            val = d.get(m.ts) or d.get("ts")
            ts = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        except Exception:
            ts = None
    if ts is None and (d.get(m.date) and d.get(m.time)):
        try:
            ts = datetime.fromisoformat(f"{d[m.date]}T{d[m.time]}+00:00")
        except Exception:
            ts = None
    if ts is None:
        ts = datetime.utcnow()

    return ZabbixEvent(device_id=device_id, problem=problem, severity=severity, status=status, ts=ts)
