"""
Remediation Execution Engine.

Handles the safe execution of actions, including dry-runs and logging.
"""

import logging
from typing import Dict, Any, Optional
from .actions import get_action
from ..collectors.snmp_monitor import load_devices_from_yaml, DeviceConfig

logger = logging.getLogger(__name__)

class RemediationEngine:
    """Engine to execute remediation actions."""
    
    def __init__(self):
        self.devices: Dict[str, DeviceConfig] = {}
        
    async def load_devices(self):
        """Load device config."""
        # Reuse the shared device loader
        import os
        config_path = os.getenv("DEVICE_CONFIG", "data/devices.yaml")
        dev_list = await load_devices_from_yaml(config_path)
        self.devices = {d.device_id: d for d in dev_list}

    async def run_action(self, action_name: str, device_id: str, params: Dict[str, Any], dry_run: bool = True) -> Dict[str, Any]:
        """
        Run a remediation action.
        
        Args:
            action_name: ID of the action (e.g., 'clear_interface_counters')
            device_id: Target device ID
            params: Parameters for the action
            dry_run: If True, only simulate
            
        Returns:
            Dict with status and output
        """
        if not self.devices:
            await self.load_devices()
            
        device = self.devices.get(device_id)
        if not device:
            return {"status": "error", "message": f"Device {device_id} not found"}
            
        action = get_action(action_name)
        if not action:
            return {"status": "error", "message": f"Action {action_name} not found"}
            
        try:
            if dry_run:
                logger.info(f"Dry-run: {action_name} on {device_id}")
                output = await action.dry_run(device, params)
                return {"status": "success", "mode": "dry_run", "output": output}
            else:
                logger.info(f"EXECUTING: {action_name} on {device_id}")
                output = await action.execute(device, params)
                return {"status": "success", "mode": "execute", "output": output}
                
        except Exception as e:
            logger.error(f"Action failed: {e}")
            return {"status": "error", "message": str(e)}

# Singleton
remediator = RemediationEngine()
