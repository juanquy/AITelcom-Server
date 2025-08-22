from datetime import datetime
from typing import Any, List

from .sandvine import SandvineMetric
from ..settings import SandvineMapping


def parse_metrics(payload: Any, mapping: SandvineMapping | None = None) -> List[SandvineMetric]:
    if not isinstance(payload, list):
        return []
    m = mapping or SandvineMapping()
    out: List[SandvineMetric] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        try:
            device_id = item.get(m.device_id) or item.get("device_id")
            ts_raw = item.get(m.ts) or item.get("ts")
            if not device_id or not ts_raw:
                continue
            ts = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
            traffic = float(item.get(m.traffic_bps) or item.get("traffic_bps") or 0.0)
            latency = item.get(m.latency_ms) or item.get("latency_ms")
            loss = item.get(m.packet_loss) or item.get("packet_loss")
            out.append(
                SandvineMetric(
                    device_id=device_id,
                    ts=ts,
                    traffic_bps=traffic,
                    latency_ms=float(latency) if latency is not None else None,
                    packet_loss=float(loss) if loss is not None else None,
                )
            )
        except Exception:
            continue
    return out

