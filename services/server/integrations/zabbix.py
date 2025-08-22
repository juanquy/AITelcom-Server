from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class ZabbixEvent(BaseModel):
    device_id: str = Field(..., description="Host or endpoint identifier")
    problem: str
    severity: str = Field("info")
    status: str = Field("problem")  # problem | ok
    ts: datetime

