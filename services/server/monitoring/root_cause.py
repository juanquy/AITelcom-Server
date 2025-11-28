"""
Root cause analysis for network anomalies using LLM.

Generates natural language explanations and recommendations for detected anomalies.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import select, and_, desc
from sqlalchemy.orm import Session

from ..db import get_engine, AnomalyEventModel, DeviceHealthModel, ZabbixEventModel
from ..llm import LLMClient

logger = logging.getLogger(__name__)


class RootCauseAnalyzer:
    """Analyze anomalies and generate root cause explanations using LLM."""
    
    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client
        self.engine = get_engine()
    
    async def analyze_anomaly(self, anomaly_id: int) -> Dict[str, str]:
        """
        Analyze a specific anomaly and generate root cause + recommendations.
        
        Returns:
            Dict with 'root_cause' and 'recommended_action'
        """
        with Session(self.engine) as session:
            anomaly = session.get(AnomalyEventModel, anomaly_id)
            if not anomaly:
                raise ValueError(f"Anomaly {anomaly_id} not found")
            
            # Gather context
            context = await self._gather_context(session, anomaly)
            
            # Generate analysis using LLM
            prompt = self._build_analysis_prompt(anomaly, context)
            
            try:
                response = await self.llm.chat(prompt)
                analysis = self._parse_llm_response(response)
                
                # Update anomaly record with analysis
                anomaly.root_cause = analysis.get("root_cause")
                anomaly.recommended_action = analysis.get("recommended_action")
                session.commit()
                
                logger.info(f"Analyzed anomaly {anomaly_id}: {analysis.get('root_cause', 'N/A')[:100]}")
                
                return analysis
            
            except Exception as e:
                logger.error(f"Failed to analyze anomaly {anomaly_id}: {e}")
                return {
                    "root_cause": "Analysis failed",
                    "recommended_action": "Manual investigation required"
                }
    
    async def _gather_context(self, session: Session, anomaly: AnomalyEventModel) -> Dict:
        """Gather relevant context for anomaly analysis."""
        context = {
            "recent_anomalies": [],
            "zabbix_problems": [],
            "device_history": [],
        }
        
        # Get other recent anomalies on same device (last 30 minutes)
        cutoff = anomaly.detected_at - timedelta(minutes=30)
        recent_anomalies_query = select(AnomalyEventModel).where(
            and_(
                AnomalyEventModel.device_id == anomaly.device_id,
                AnomalyEventModel.detected_at >= cutoff,
                AnomalyEventModel.id != anomaly.id
            )
        ).order_by(desc(AnomalyEventModel.detected_at)).limit(5)
        
        for other_anomaly in session.execute(recent_anomalies_query).scalars():
            context["recent_anomalies"].append({
                "metric": other_anomaly.metric_name,
                "type": other_anomaly.anomaly_type,
                "severity": other_anomaly.severity,
                "time": other_anomaly.detected_at.isoformat(),
            })
        
        # Get Zabbix problems for this device (last hour)
        zabbix_cutoff = anomaly.detected_at - timedelta(hours=1)
        zabbix_query = select(ZabbixEventModel).where(
            and_(
                ZabbixEventModel.device_id == anomaly.device_id,
                ZabbixEventModel.ts >= zabbix_cutoff
            )
        ).order_by(desc(ZabbixEventModel.ts)).limit(5)
        
        for zabbix_event in session.execute(zabbix_query).scalars():
            context["zabbix_problems"].append({
                "problem": zabbix_event.problem,
                "severity": zabbix_event.severity,
                "status": zabbix_event.status,
                "time": zabbix_event.ts.isoformat(),
            })
        
        # Get recent device health history
        health_cutoff = anomaly.detected_at - timedelta(hours=2)
        health_query = select(DeviceHealthModel).where(
            and_(
                DeviceHealthModel.device_id == anomaly.device_id,
                DeviceHealthModel.ts >= health_cutoff
            )
        ).order_by(desc(DeviceHealthModel.ts)).limit(10)
        
        for health in session.execute(health_query).scalars():
            context["device_history"].append({
                "time": health.ts.isoformat(),
                "cpu": health.cpu_pct,
                "mem": health.mem_pct,
                "temp": health.temp_c,
            })
        
        return context
    
    def _build_analysis_prompt(self, anomaly: AnomalyEventModel, context: Dict) -> str:
        """Build prompt for LLM analysis."""
        prompt = f"""You are a NOC engineer analyzing a network anomaly. Provide a concise root cause analysis and recommended actions.

**Anomaly Details:**
- Device: {anomaly.device_id}
- Metric: {anomaly.metric_name}
- Type: {anomaly.anomaly_type} ({"spike" if anomaly.anomaly_type == "spike" else "drop"})
- Severity: {anomaly.severity}
- Baseline: {anomaly.baseline_value:.2f}
- Current: {anomaly.actual_value:.2f}
- Deviation: {anomaly.z_score:.1f} standard deviations
- Detected: {anomaly.detected_at.strftime("%Y-%m-%d %H:%M:%S")}

**Recent Context:**
"""
        
        if context["recent_anomalies"]:
            prompt += "\nOther anomalies on this device (last 30 min):\n"
            for a in context["recent_anomalies"][:3]:
                prompt += f"  - {a['metric']}: {a['type']} ({a['severity']}) at {a['time']}\n"
        else:
            prompt += "\nNo other anomalies detected on this device recently.\n"
        
        if context["zabbix_problems"]:
            prompt += "\nZabbix problems (last hour):\n"
            for p in context["zabbix_problems"][:3]:
                prompt += f"  - {p['problem']} ({p['severity']}) - {p['status']}\n"
        
        prompt += """

**Your Task:**
Provide a JSON response with these fields:
1. "root_cause": Brief explanation of the most likely cause (1-2 sentences)
2. "recommended_action": Specific steps to resolve or investigate (numbered list, max 3 items)

**Response Format:**
```json
{
  "root_cause": "...",
  "recommended_action": "1. ... 2. ... 3. ..."
}
```

Respond ONLY with the JSON, no other text."""
        
        return prompt
    
    def _parse_llm_response(self, response: str) -> Dict[str, str]:
        """Parse LLM JSON response."""
        try:
            # Try to extract JSON from response
            if "```json" in response:
                start = response.find("```json") + 7
                end = response.find("```", start)
                json_str = response[start:end].strip()
            elif "```" in response:
                start = response.find("```") + 3
                end = response.find("```", start)
                json_str = response[start:end].strip()
            else:
                json_str = response.strip()
            
            data = json.loads(json_str)
            
            return {
                "root_cause": data.get("root_cause", "Unknown cause"),
                "recommended_action": data.get("recommended_action", "Investigate manually"),
            }
        
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            # Fallback: use raw response
            return {
                "root_cause": response[:200],
                "recommended_action": "Review system logs and metrics manually"
            }
    
    async def analyze_pending_anomalies(self) -> int:
        """
        Analyze all anomalies that don't have root cause analysis yet.
        
        Returns:
            Number of anomalies analyzed
        """
        with Session(self.engine) as session:
            # Get anomalies without root cause analysis
            pending_query = select(AnomalyEventModel).where(
                and_(
                    AnomalyEventModel.root_cause.is_(None),
                    AnomalyEventModel.resolved_at.is_(None)
                )
            ).order_by(
                AnomalyEventModel.severity.desc(),
                AnomalyEventModel.detected_at.desc()
            ).limit(10)  # Analyze up to 10 at a time to avoid overload
            
            anomaly_ids = [a.id for a in session.execute(pending_query).scalars()]
        
        analyzed_count = 0
        for anomaly_id in anomaly_ids:
            try:
                await self.analyze_anomaly(anomaly_id)
                analyzed_count += 1
            except Exception as e:
                logger.error(f"Failed to analyze anomaly {anomaly_id}: {e}")
        
        return analyzed_count


# Background task for continuous analysis
async def root_cause_analysis_loop(llm_client: LLMClient, interval_seconds: int = 120):
    """
    Continuously analyze pending anomalies.
    
    Args:
        llm_client: LLM client for generating analyses
        interval_seconds: How often to check for pending anomalies (default: 120 seconds)
    """
    import asyncio
    from datetime import timedelta
    
    analyzer = RootCauseAnalyzer(llm_client)
    
    while True:
        try:
            analyzed = await analyzer.analyze_pending_anomalies()
            if analyzed > 0:
                logger.info(f"Analyzed {analyzed} anomalies")
        
        except Exception as e:
            logger.error(f"Error in root cause analysis loop: {e}")
        
        await asyncio.sleep(interval_seconds)
