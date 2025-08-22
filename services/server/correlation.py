from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Any

from .integrations.zabbix import ZabbixEvent
from .integrations.sandvine import SandvineMetric


@dataclass
class CorrelatedIncident:
    site_id: str
    window_start: datetime
    window_end: datetime
    devices: List[str]
    status_summary: Dict[str, int]
    metrics_summary: Dict[str, Any]
    evidence: Dict[str, Any]
    confidence: float


def correlate(
    zabbix_events: List[ZabbixEvent],
    sandvine_metrics: List[SandvineMetric],
    site_map: Dict[str, str],
    window_sec: int = 300,
) -> List[CorrelatedIncident]:
    # Index devices by site
    by_site_events: Dict[str, List[ZabbixEvent]] = {}
    by_site_metrics: Dict[str, List[SandvineMetric]] = {}
    for ev in zabbix_events:
        site = site_map.get(ev.device_id, "unknown")
        by_site_events.setdefault(site, []).append(ev)
    for m in sandvine_metrics:
        site = site_map.get(m.device_id, "unknown")
        by_site_metrics.setdefault(site, []).append(m)

    incidents: List[CorrelatedIncident] = []
    dt = timedelta(seconds=window_sec)

    for site, events in by_site_events.items():
        if not events:
            continue
        # Define window from min to max event ts expanded by +/- window
        min_ts = min(ev.ts for ev in events) - dt
        max_ts = max(ev.ts for ev in events) + dt
        metrics = [m for m in by_site_metrics.get(site, []) if min_ts <= m.ts <= max_ts]

        status_summary: Dict[str, int] = {}
        for ev in events:
            key = f"{ev.severity}:{ev.status}"
            status_summary[key] = status_summary.get(key, 0) + 1

        # Simple anomaly flags from metrics
        high_loss = sum(1 for m in metrics if (m.packet_loss or 0) >= 5.0)
        high_latency = sum(1 for m in metrics if (m.latency_ms or 0) >= 50.0)
        traffic_drop = sum(1 for m in metrics if m.traffic_bps <= 1.0)

        metrics_summary = {
            "samples": len(metrics),
            "high_loss_samples": high_loss,
            "high_latency_samples": high_latency,
            "near_zero_traffic_samples": traffic_drop,
        }

        # Confidence heuristic
        sev_weight = sum(
            (3 if k.startswith("high:") else 2 if k.startswith("average:") else 1) * v
            for k, v in status_summary.items()
        )
        metric_weight = high_loss * 2 + high_latency * 1.5 + traffic_drop * 1
        confidence = min(0.99, (sev_weight * 0.1 + metric_weight * 0.05))

        incidents.append(
            CorrelatedIncident(
                site_id=site,
                window_start=min_ts,
                window_end=max_ts,
                devices=list({ev.device_id for ev in events} | {m.device_id for m in metrics}),
                status_summary=status_summary,
                metrics_summary=metrics_summary,
                evidence={
                    "zabbix_events": [ev.model_dump() for ev in events],
                    "sandvine_metrics": [m.model_dump() for m in metrics],
                },
                confidence=round(confidence, 2),
            )
        )

    return incidents

