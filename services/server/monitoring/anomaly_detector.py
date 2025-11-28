"""
Anomaly detection engine for network metrics.

Uses statistical methods (Z-score) to detect deviations from baseline behavior.
"""

from __future__ import annotations

import logging
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select, and_, desc
from sqlalchemy.orm import Session

from ..db import (
    get_engine,
    DeviceHealthModel,
    InterfaceStatsModel,
    OpticalMetricsModel,
    AnomalyEventModel,
    BaselineMetricsModel,
)

logger = logging.getLogger(__name__)


class AnomalyDetector:
    """Detect anomalies in network metrics using statistical methods."""
    
    def __init__(self, z_score_threshold: float = 3.0, baseline_window_days: int = 7):
        """
        Initialize anomaly detector.
        
        Args:
            z_score_threshold: Number of standard deviations for anomaly detection (default: 3.0)
            baseline_window_days: Rolling window size for baseline calculation (default: 7 days)
        """
        self.z_score_threshold = z_score_threshold
        self.baseline_window_days = baseline_window_days
        self.engine = get_engine()
    
    def compute_baselines(self) -> int:
        """
        Compute baseline statistics for all devices and metrics.
        
        Returns:
            Number of baselines computed
        """
        now = datetime.now().astimezone()
        cutoff = now - timedelta(days=self.baseline_window_days)
        baselines_created = 0
        
        with Session(self.engine) as session:
            # Get unique devices from device_health table
            devices_query = select(DeviceHealthModel.device_id).distinct().where(
                DeviceHealthModel.ts >= cutoff
            )
            device_ids = [row[0] for row in session.execute(devices_query).all()]
            
            for device_id in device_ids:
                # Compute baselines for CPU
                baseline = self._compute_metric_baseline(
                    session, device_id, "cpu_pct", DeviceHealthModel, cutoff
                )
                if baseline:
                    baselines_created += 1
                    self._save_baseline(session, device_id, "cpu_pct", baseline, now)
                
                # Compute baselines for Memory
                baseline = self._compute_metric_baseline(
                    session, device_id, "mem_pct", DeviceHealthModel, cutoff
                )
                if baseline:
                    baselines_created += 1
                    self._save_baseline(session, device_id, "mem_pct", baseline, now)
                
                # Compute baselines for Temperature
                baseline = self._compute_metric_baseline(
                    session, device_id, "temp_c", DeviceHealthModel, cutoff
                )
                if baseline:
                    baselines_created += 1
                    self._save_baseline(session, device_id, "temp_c", baseline, now)
            
            session.commit()
        
        logger.info(f"Computed {baselines_created} baselines")
        return baselines_created
    
    def _compute_metric_baseline(
        self,
        session: Session,
        device_id: str,
        metric_name: str,
        model_class,
        cutoff: datetime
    ) -> Optional[Dict]:
        """Compute baseline statistics for a specific metric."""
        # Get metric values from the last N days
        query = select(getattr(model_class, metric_name)).where(
            and_(
                model_class.device_id == device_id,
                model_class.ts >= cutoff,
                getattr(model_class, metric_name).isnot(None)
            )
        )
        
        values = [row[0] for row in session.execute(query).all() if row[0] is not None]
        
        if len(values) < 10:  # Need at least 10 samples for meaningful baseline
            return None
        
        try:
            mean = statistics.mean(values)
            std_dev = statistics.stdev(values)
            values_sorted = sorted(values)
            
            return {
                "mean": mean,
                "std_dev": std_dev,
                "min": min(values),
                "max": max(values),
                "p5": values_sorted[int(len(values) * 0.05)],
                "p95": values_sorted[int(len(values) * 0.95)],
                "sample_count": len(values),
            }
        except Exception as e:
            logger.error(f"Failed to compute baseline for {device_id}.{metric_name}: {e}")
            return None
    
    def _save_baseline(
        self,
        session: Session,
        device_id: str,
        metric_name: str,
        baseline: Dict,
        computed_at: datetime
    ):
        """Save computed baseline to database."""
        baseline_record = BaselineMetricsModel(
            device_id=device_id,
            metric_name=metric_name,
            computed_at=computed_at,
            window_days=self.baseline_window_days,
            mean_value=baseline["mean"],
            std_dev=baseline["std_dev"],
            min_value=baseline["min"],
            max_value=baseline["max"],
            p5_value=baseline.get("p5"),
            p95_value=baseline.get("p95"),
            sample_count=baseline["sample_count"],
        )
        session.add(baseline_record)
    
    def detect_anomalies_in_latest_metrics(self) -> List[Dict]:
        """
        Check latest metrics against baselines and detect anomalies.
        
        Returns:
            List of detected anomalies
        """
        anomalies = []
        now = datetime.now().astimezone()
        
        with Session(self.engine) as session:
            # Get all devices with recent metrics (last 5 minutes)
            recent_cutoff = now - timedelta(minutes=5)
            
            devices_query = select(DeviceHealthModel.device_id).distinct().where(
                DeviceHealthModel.ts >= recent_cutoff
            )
            device_ids = [row[0] for row in session.execute(devices_query).all()]
            
            for device_id in device_ids:
                # Check CPU anomalies
                anomaly = self._detect_metric_anomaly(
                    session, device_id, "cpu_pct", DeviceHealthModel, now
                )
                if anomaly:
                    anomalies.append(anomaly)
                    self._save_anomaly(session, anomaly)
                
                # Check Memory anomalies
                anomaly = self._detect_metric_anomaly(
                    session, device_id, "mem_pct", DeviceHealthModel, now
                )
                if anomaly:
                    anomalies.append(anomaly)
                    self._save_anomaly(session, anomaly)
                
                # Check Temperature anomalies
                anomaly = self._detect_metric_anomaly(
                    session, device_id, "temp_c", DeviceHealthModel, now
                )
                if anomaly:
                    anomalies.append(anomaly)
                    self._save_anomaly(session, anomaly)
            
            session.commit()
        
        if anomalies:
            logger.info(f"Detected {len(anomalies)} anomalies")
        
        return anomalies
    
    def _detect_metric_anomaly(
        self,
        session: Session,
        device_id: str,
        metric_name: str,
        model_class,
        now: datetime
    ) -> Optional[Dict]:
        """Detect anomaly for a specific metric."""
        # Get latest metric value
        latest_query = select(model_class).where(
            and_(
                model_class.device_id == device_id,
                getattr(model_class, metric_name).isnot(None)
            )
        ).order_by(desc(model_class.ts)).limit(1)
        
        latest_record = session.execute(latest_query).scalar_one_or_none()
        if not latest_record:
            return None
        
        current_value = getattr(latest_record, metric_name)
        if current_value is None:
            return None
        
        # Get latest baseline
        baseline_query = select(BaselineMetricsModel).where(
            and_(
                BaselineMetricsModel.device_id == device_id,
                BaselineMetricsModel.metric_name == metric_name
            )
        ).order_by(desc(BaselineMetricsModel.computed_at)).limit(1)
        
        baseline = session.execute(baseline_query).scalar_one_or_none()
        if not baseline:
            # No baseline available yet
            return None
        
        # Calculate Z-score
        if baseline.std_dev == 0:
            return None  # Can't compute Z-score with zero std dev
        
        z_score = (current_value - baseline.mean_value) / baseline.std_dev
        
        # Check if anomaly
        if abs(z_score) < self.z_score_threshold:
            return None  # Within normal range
        
        # Determine anomaly type and severity
        anomaly_type = "spike" if z_score > 0 else "drop"
        
        if abs(z_score) >= 5.0:
            severity = "critical"
        elif abs(z_score) >= 4.0:
            severity = "warning"
        else:
            severity = "info"
        
        # Calculate confidence (higher Z-score = higher confidence)
        confidence = min(abs(z_score) / 6.0, 1.0)  # Cap at 1.0
        
        return {
            "device_id": device_id,
            "metric_name": metric_name,
            "anomaly_type": anomaly_type,
            "severity": severity,
            "baseline_value": baseline.mean_value,
            "actual_value": current_value,
            "z_score": z_score,
            "confidence": confidence,
            "detected_at": now,
        }
    
    def _save_anomaly(self, session: Session, anomaly: Dict):
        """Save detected anomaly to database."""
        # Check if similar anomaly already exists in last 5 minutes (avoid duplicates)
        recent_cutoff = anomaly["detected_at"] - timedelta(minutes=5)
        existing_query = select(AnomalyEventModel).where(
            and_(
                AnomalyEventModel.device_id == anomaly["device_id"],
                AnomalyEventModel.metric_name == anomaly["metric_name"],
                AnomalyEventModel.detected_at >= recent_cutoff,
                AnomalyEventModel.resolved_at.is_(None)
            )
        )
        
        existing = session.execute(existing_query).scalar_one_or_none()
        if existing:
            # Update existing anomaly instead of creating duplicate
            existing.actual_value = anomaly["actual_value"]
            existing.z_score = anomaly["z_score"]
            existing.confidence = anomaly["confidence"]
            return
        
        # Create new anomaly record
        anomaly_record = AnomalyEventModel(
            detected_at=anomaly["detected_at"],
            device_id=anomaly["device_id"],
            metric_name=anomaly["metric_name"],
            anomaly_type=anomaly["anomaly_type"],
            severity=anomaly["severity"],
            baseline_value=anomaly["baseline_value"],
            actual_value=anomaly["actual_value"],
            z_score=anomaly["z_score"],
            confidence=anomaly["confidence"],
            # root_cause and recommended_action will be filled by LLM later
        )
        session.add(anomaly_record)
    
    def get_active_anomalies(self, limit: int = 100) -> List[Dict]:
        """Get all unresolved anomalies, ordered by severity and time."""
        with Session(self.engine) as session:
            query = select(AnomalyEventModel).where(
                AnomalyEventModel.resolved_at.is_(None)
            ).order_by(
                # Order by severity (critical first), then by time (newest first)
                AnomalyEventModel.severity.desc(),
                AnomalyEventModel.detected_at.desc()
            ).limit(limit)
            
            results = []
            for anomaly in session.execute(query).scalars():
                results.append({
                    "id": anomaly.id,
                    "detected_at": anomaly.detected_at.isoformat(),
                    "device_id": anomaly.device_id,
                    "metric_name": anomaly.metric_name,
                    "anomaly_type": anomaly.anomaly_type,
                    "severity": anomaly.severity,
                    "baseline_value": anomaly.baseline_value,
                    "actual_value": anomaly.actual_value,
                    "z_score": anomaly.z_score,
                    "confidence": anomaly.confidence,
                    "root_cause": anomaly.root_cause,
                    "recommended_action": anomaly.recommended_action,
                    "operator_feedback": anomaly.operator_feedback,
                })
            
            return results
    
    def mark_anomaly_resolved(self, anomaly_id: int, user_id: Optional[int] = None):
        """Mark an anomaly as resolved."""
        with Session(self.engine) as session:
            anomaly = session.get(AnomalyEventModel, anomaly_id)
            if anomaly:
                anomaly.resolved_at = datetime.now().astimezone()
                anomaly.resolved_by = user_id
                session.commit()
    
    def provide_feedback(self, anomaly_id: int, feedback: str):
        """
        Operator provides feedback on anomaly detection accuracy.
        
        Args:
            anomaly_id: ID of the anomaly event
            feedback: One of 'correct', 'incorrect', 'false_positive'
        """
        valid_feedback = ["correct", "incorrect", "false_positive"]
        if feedback not in valid_feedback:
            raise ValueError(f"Invalid feedback. Must be one of: {valid_feedback}")
        
        with Session(self.engine) as session:
            anomaly = session.get(AnomalyEventModel, anomaly_id)
            if anomaly:
                anomaly.operator_feedback = feedback
                session.commit()


# Background task runner
async def anomaly_detection_loop(interval_seconds: int = 60):
    """
    Continuously run anomaly detection.
    
    Args:
        interval_seconds: How often to check for anomalies (default: 60 seconds)
    """
    import asyncio
    
    detector = AnomalyDetector()
    
    # Compute initial baselines
    logger.info("Computing initial baselines...")
    detector.compute_baselines()
    
    last_baseline_update = datetime.now()
    
    while True:
        try:
            # Detect anomalies in latest metrics
            anomalies = detector.detect_anomalies_in_latest_metrics()
            
            # Recompute baselines daily
            if (datetime.now() - last_baseline_update).total_seconds() > 86400:
                logger.info("Updating baselines (daily refresh)...")
                detector.compute_baselines()
                last_baseline_update = datetime.now()
            
        except Exception as e:
            logger.error(f"Error in anomaly detection loop: {e}")
        
        await asyncio.sleep(interval_seconds)
