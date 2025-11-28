"""
Remediation Actions Library.

Defines safe, pre-approved actions that can be executed on network devices.
"""

import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from ..collectors.snmp_monitor import DeviceConfig

logger = logging.getLogger(__name__)

class RemediationAction(ABC):
    """Base class for all remediation actions."""
    
    name: str = "generic_action"
    description: str = "Generic action"
    risk_level: str = "low" # low, medium, high
    
    @abstractmethod
    async def dry_run(self, device: DeviceConfig, params: Dict[str, Any]) -> str:
        """Simulate the action and return expected changes."""
        pass

    @abstractmethod
    async def execute(self, device: DeviceConfig, params: Dict[str, Any]) -> str:
        """Execute the action and return result."""
        pass


class ClearCounters(RemediationAction):
    """Clears interface counters (Safe)."""
    
    name = "clear_interface_counters"
    description = "Clears statistics for a specific interface."
    risk_level = "low"
    
    async def dry_run(self, device: DeviceConfig, params: Dict[str, Any]) -> str:
        iface = params.get("interface")
        return f"Would clear counters for interface {iface} on {device.hostname}"

    async def execute(self, device: DeviceConfig, params: Dict[str, Any]) -> str:
        iface = params.get("interface")
        # In a real app, use NAPALM or Netmiko here
        # For MVP/Demo, we simulate
        logger.info(f"Clearing counters for {iface} on {device.device_id}")
        return f"Successfully cleared counters for {iface}"


class BounceInterface(RemediationAction):
    """Disable and re-enable an interface (High Risk)."""
    
    name = "bounce_interface"
    description = "Shut/No-shut an interface to reset connection."
    risk_level = "high"
    
    async def dry_run(self, device: DeviceConfig, params: Dict[str, Any]) -> str:
        iface = params.get("interface")
        return f"WARNING: Will shut down and re-enable {iface} on {device.hostname}. Traffic will be interrupted!"

    async def execute(self, device: DeviceConfig, params: Dict[str, Any]) -> str:
        iface = params.get("interface")
        logger.warning(f"Bouncing interface {iface} on {device.device_id}")
        # Simulate delay
        import asyncio
        await asyncio.sleep(2)
        return f"Interface {iface} bounced successfully. Link is UP."


class CheckOpticalLevels(RemediationAction):
    """Diagnostic: Check current optical levels (Safe)."""
    
    name = "check_optical_levels"
    description = "Fetch real-time optical metrics for diagnosis."
    risk_level = "low"
    
    async def dry_run(self, device: DeviceConfig, params: Dict[str, Any]) -> str:
        iface = params.get("interface")
        return f"Would fetch optical levels for {iface}"

    async def execute(self, device: DeviceConfig, params: Dict[str, Any]) -> str:
        iface = params.get("interface")
        # Simulate fetch
        return f"Rx: -4.5 dBm, Tx: -2.1 dBm (Healthy)"


# Registry of available actions
ACTIONS_REGISTRY = {
    "clear_interface_counters": ClearCounters(),
    "bounce_interface": BounceInterface(),
    "check_optical_levels": CheckOpticalLevels(),
}

def get_action(name: str) -> Optional[RemediationAction]:
    return ACTIONS_REGISTRY.get(name)
