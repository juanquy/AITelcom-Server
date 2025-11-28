"""
Event Correlation Engine.

Groups related alerts from different sources (SNMP, Zabbix, Syslog, AI Anomalies)
into unified "Incidents" to reduce alert fatigue.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class Alert:
    """Normalized alert structure."""
    source: str  # 'snmp', 'zabbix', 'ai', 'syslog'
    device_id: str
    severity: str  # 'critical', 'warning', 'info'
    message: str
    timestamp: datetime
    details: Dict

@dataclass
class Incident:
    """Group of related alerts."""
    id: str
    start_time: datetime
    end_time: Optional[datetime]
    primary_device: str
    alerts: List[Alert]
    status: str  # 'active', 'resolved'
    summary: str

class CorrelationEngine:
    """Correlates alerts into incidents."""
    
    def __init__(self, window_seconds: int = 300):
        self.window_seconds = window_seconds
        self.active_incidents: Dict[str, Incident] = {}  # device_id -> Incident
        
    def process_alert(self, alert: Alert) -> Optional[Incident]:
        """Process a new alert and add to an incident."""
        # Simple topology-based correlation: Group by device_id
        # Advanced: Use topology map to group by site or downstream devices
        
        device_id = alert.device_id
        now = datetime.now().astimezone()
        
        if device_id in self.active_incidents:
            incident = self.active_incidents[device_id]
            
            # Check if incident is stale (no new alerts for > window)
            last_alert_time = max(a.timestamp for a in incident.alerts)
            if (now - last_alert_time).total_seconds() > self.window_seconds:
                # Close old incident and start new one
                self.close_incident(device_id)
                return self._create_new_incident(alert)
            
            # Add to existing incident
            incident.alerts.append(alert)
            incident.end_time = now # Update last activity
            self._update_summary(incident)
            return incident
            
        else:
            return self._create_new_incident(alert)
            
    def _create_new_incident(self, alert: Alert) -> Incident:
        """Create a new incident from an alert."""
        import uuid
        incident = Incident(
            id=str(uuid.uuid4()),
            start_time=alert.timestamp,
            end_time=alert.timestamp,
            primary_device=alert.device_id,
            alerts=[alert],
            status="active",
            summary=f"Incident on {alert.device_id}: {alert.message}"
        )
        self.active_incidents[alert.device_id] = incident
        logger.info(f"Created new incident {incident.id} for {alert.device_id}")
        return incident
    
    def _update_summary(self, incident: Incident):
        """Update incident summary based on alerts."""
        critical_count = sum(1 for a in incident.alerts if a.severity == 'critical')
        sources = set(a.source for a in incident.alerts)
        incident.summary = f"{len(incident.alerts)} alerts ({critical_count} critical) from {', '.join(sources)} on {incident.primary_device}"

    def close_incident(self, device_id: str):
        """Close an active incident."""
        if device_id in self.active_incidents:
            incident = self.active_incidents.pop(device_id)
            incident.status = "resolved"
            logger.info(f"Closed incident {incident.id} for {device_id}")
            # TODO: Save to database history

# Singleton instance
engine = CorrelationEngine()

async def correlate_event(source: str, device_id: str, severity: str, message: str, details: Dict = None):
    """Public API to ingest events."""
    alert = Alert(
        source=source,
        device_id=device_id,
        severity=severity,
        message=message,
        timestamp=datetime.now().astimezone(),
        details=details or {}
    )
    engine.process_alert(alert)
