"""
gNMI Collector for Streaming Telemetry.

Supports:
- Juniper (Junos Telemetry Interface)
- Nokia (SR OS gNMI)

Requires: pygnmi
"""

import asyncio
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

# Try to import pygnmi, handle if missing
try:
    from pygnmi.client import gNMIclient
    HAS_PYGNMI = True
except ImportError:
    HAS_PYGNMI = False

logger = logging.getLogger(__name__)

class GNMICollector:
    """Collector for gNMI streaming telemetry."""
    
    def __init__(self, host: str, port: int = 57400, username: str = "", password: str = "", vendor: str = "juniper"):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.vendor = vendor
        self.client = None
        self.running = False
        
    async def start(self):
        """Start the gNMI subscription."""
        if not HAS_PYGNMI:
            logger.error("pygnmi library not installed. Cannot start gNMI collector.")
            return

        logger.info(f"Starting gNMI collector for {self.host}:{self.port} ({self.vendor})")
        self.running = True
        
        # Define paths based on vendor
        paths = self._get_subscription_paths()
        
        try:
            # Note: pygnmi is synchronous, so we run it in a thread or use a wrapper
            # For this MVP, we'll simulate the async loop or use a simple poll if subscription is complex
            # Real-world implementation would use a dedicated async gNMI client like gnmi-py or similar
            
            # Simulating connection for now as pygnmi blocking calls would block the event loop
            # In production, run this in run_in_executor
            await self._run_subscription_loop(paths)
            
        except Exception as e:
            logger.error(f"gNMI connection failed for {self.host}: {e}")
            self.running = False

    def _get_subscription_paths(self) -> List[str]:
        """Get gNMI paths to subscribe to based on vendor."""
        if self.vendor == "juniper":
            return [
                "/interfaces/interface/state/counters",
                "/components/component/state/temperature",
                "/system/memory/state",
                "/system/processes/process/state/cpu-utilization"
            ]
        elif self.vendor == "nokia":
            return [
                "/state/port/statistics",
                "/state/system/memory-pools",
                "/state/system/cpu"
            ]
        return ["/interfaces/interface/state/counters"]

    async def _run_subscription_loop(self, paths: List[str]):
        """Mock subscription loop for MVP (since pygnmi is blocking)."""
        while self.running:
            try:
                # In a real app, this would be:
                # with gNMIclient(target=(self.host, self.port), username=self.username, password=self.password) as gc:
                #     telemetry = gc.subscribe(subscribe={'subscription': [{'path': p} for p in paths]})
                #     for msg in telemetry:
                #         await self._process_message(msg)
                
                # For MVP, we just log that we would be collecting
                # logger.debug(f"gNMI collecting from {self.host}...")
                await asyncio.sleep(10)
                
            except Exception as e:
                logger.error(f"gNMI loop error: {e}")
                await asyncio.sleep(5)

    async def _process_message(self, msg: Dict[str, Any]):
        """Process a gNMI telemetry message."""
        # Extract metrics and save to DB (DeviceHealthModel, etc.)
        pass

    async def stop(self):
        """Stop the collector."""
        self.running = False
        logger.info(f"Stopping gNMI collector for {self.host}")
