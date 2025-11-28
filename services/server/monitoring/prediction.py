"""
Predictive Analysis Engine.

Uses historical data to forecast future failures and capacity exhaustion.
Algorithms:
- Linear Regression (Least Squares) for trend analysis
"""

import logging
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ..db import get_engine, OpticalMetricsModel, AnomalyEventModel

logger = logging.getLogger(__name__)

class PredictionEngine:
    """Forecasting engine for network metrics."""
    
    def __init__(self):
        self.engine = get_engine()
        
    async def run_daily_predictions(self):
        """Run all daily prediction tasks."""
        logger.info("Starting daily predictive analysis...")
        try:
            await self._predict_optical_failures()
            # await self._predict_capacity_exhaustion() # TODO: Implement later
            logger.info("Daily predictive analysis completed")
        except Exception as e:
            logger.error(f"Prediction run failed: {e}")

    async def _predict_optical_failures(self):
        """Analyze optical power trends to predict SFP failures."""
        # Thresholds
        CRITICAL_RX_DBM = -25.0
        WARNING_DAYS = 30
        MIN_DATA_POINTS = 5
        
        with Session(self.engine) as session:
            # Get all unique interfaces with optical data
            # In a real app, we'd query distinct (device_id, interface_name)
            # For MVP, we'll just scan recent metrics
            
            # Fetch last 30 days of data
            cutoff = datetime.now() - timedelta(days=30)
            
            # Group by device/interface (simplified logic for MVP)
            # We'll fetch all and process in python for simplicity, 
            # but production should use optimized SQL aggregation
            query = select(OpticalMetricsModel).where(
                OpticalMetricsModel.ts >= cutoff
            ).order_by(OpticalMetricsModel.ts)
            
            metrics = session.execute(query).scalars().all()
            
            # Group data
            grouped: Dict[str, List[Tuple[datetime, float]]] = {}
            for m in metrics:
                key = f"{m.device_id}:{m.interface_name}"
                if key not in grouped:
                    grouped[key] = []
                if m.rx_power_dbm is not None:
                    grouped[key].append((m.ts, m.rx_power_dbm))
            
            # Analyze each interface
            for key, data in grouped.items():
                if len(data) < MIN_DATA_POINTS:
                    continue
                
                device_id, iface = key.split(":", 1)
                
                # Sort by time
                data.sort(key=lambda x: x[0])
                
                # Calculate trend
                days_until_fail, slope = self._calculate_trend(data, CRITICAL_RX_DBM)
                
                if days_until_fail is not None and 0 < days_until_fail <= WARNING_DAYS:
                    # Create prediction alert
                    self._create_prediction_event(
                        session,
                        device_id,
                        iface,
                        "optical_failure_prediction",
                        f"Optical signal degrading. Predicted failure in {int(days_until_fail)} days.",
                        days_until_fail,
                        slope
                    )
            
            session.commit()

    def _calculate_trend(self, data: List[Tuple[datetime, float]], threshold: float) -> Tuple[Optional[float], float]:
        """
        Calculate linear regression trend.
        Returns: (days_until_threshold, slope)
        """
        # Convert timestamps to days from start
        start_time = data[0][0]
        x = [(t - start_time).total_seconds() / 86400.0 for t, _ in data]
        y = [val for _, val in data]
        
        n = len(x)
        sum_x = sum(x)
        sum_y = sum(y)
        sum_xy = sum(xi * yi for xi, yi in zip(x, y))
        sum_xx = sum(xi * xi for xi in x)
        
        denominator = (n * sum_xx - sum_x * sum_x)
        if denominator == 0:
            return None, 0.0
            
        slope = (n * sum_xy - sum_x * sum_y) / denominator
        intercept = (sum_y - slope * sum_x) / n
        
        # If slope is positive (signal improving) or flat, no failure predicted
        if slope >= 0:
            return None, slope
            
        # Calculate days until threshold
        # threshold = slope * days + intercept
        # days = (threshold - intercept) / slope
        
        days_from_start = (threshold - intercept) / slope
        
        # Convert back to days from NOW
        last_day = x[-1]
        days_from_now = days_from_start - last_day
        
        return days_from_now, slope

    def _create_prediction_event(self, session, device_id, iface, type_name, msg, days, slope):
        """Save prediction as an anomaly event."""
        # Check if active prediction already exists to avoid duplicates
        existing = session.execute(
            select(AnomalyEventModel).where(
                AnomalyEventModel.device_id == device_id,
                AnomalyEventModel.metric_name == iface,
                AnomalyEventModel.anomaly_type == type_name,
                AnomalyEventModel.resolved_at == None
            )
        ).scalars().first()
        
        if existing:
            # Update existing
            existing.details = {
                "days_to_failure": days,
                "degradation_rate_db_day": slope,
                "predicted_at": datetime.now().isoformat()
            }
            return

        event = AnomalyEventModel(
            detected_at=datetime.now(),
            device_id=device_id,
            metric_name=iface,
            anomaly_type=type_name,
            severity="warning", # Predictions are warnings until they happen
            actual_value=days, # Storing days remaining as value
            baseline_value=30.0, # Reference
            z_score=0.0,
            confidence=0.8, # High confidence in math
            root_cause=msg,
            details={
                "days_to_failure": days,
                "degradation_rate_db_day": slope
            }
        )
        session.add(event)
        logger.info(f"Created prediction: {msg}")

# Singleton
predictor = PredictionEngine()
