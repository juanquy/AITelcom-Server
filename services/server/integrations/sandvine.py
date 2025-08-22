from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class SandvineMetric(BaseModel):
    device_id: str = Field(..., description="Edge or aggregator identifier")
    ts: datetime
    traffic_bps: float = 0.0
    latency_ms: Optional[float] = None
    packet_loss: Optional[float] = None  # percent

