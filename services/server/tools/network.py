from typing import Dict, Any, Optional
import os

from ..config import (
    load_cisco_from_env,
    load_juniper_from_env,
    load_nokia_from_env,
    load_cambium_from_env,
)
from .vendors.cisco import CiscoTools
from .vendors.juniper import JuniperTools
from .vendors.nokia import NokiaSROSTools
from .vendors.cambium import CambiumTools


class NetworkTools:
    def __init__(self) -> None:
        # In production, inject Nornir/NAPALM/pyATS sessions and inventory here
        self._cisco: Optional[CiscoTools] = None
        self._juniper: Optional[JuniperTools] = None
        self._nokia: Optional[NokiaSROSTools] = None
        self._cambium: Optional[CambiumTools] = None
        cisco_cfg = load_cisco_from_env()
        if cisco_cfg.host and cisco_cfg.username and cisco_cfg.password:
            self._cisco = CiscoTools(
                host=cisco_cfg.host,
                username=cisco_cfg.username,
                password=cisco_cfg.password,
            )
        junos_cfg = load_juniper_from_env()
        if junos_cfg.host and junos_cfg.username and junos_cfg.password:
            self._juniper = JuniperTools(
                host=junos_cfg.host,
                username=junos_cfg.username,
                password=junos_cfg.password,
            )
        nokia_cfg = load_nokia_from_env()
        if nokia_cfg.host and nokia_cfg.username and nokia_cfg.password:
            self._nokia = NokiaSROSTools(
                host=nokia_cfg.host,
                username=nokia_cfg.username,
                password=nokia_cfg.password,
            )
        cambium_cfg = load_cambium_from_env()
        if cambium_cfg.base_url and cambium_cfg.api_token:
            self._cambium = CambiumTools(
                base_url=cambium_cfg.base_url,
                api_token=cambium_cfg.api_token,
            )

    def read_device_facts(self, device: str) -> Dict[str, Any]:
        # Prefer Cisco NAPALM if configured and device matches target host
        if self._cisco and device in (self._cisco.host, "cisco"):
            try:
                facts = self._cisco.get_facts()
                facts["device"] = device
                return facts
            except Exception as e:  # pragma: no cover
                return {"device": device, "error": str(e)}
        if self._juniper and device in (self._juniper.host, "junos", "juniper"):
            try:
                facts = self._juniper.get_facts()
                facts["device"] = device
                return facts
            except Exception as e:
                return {"device": device, "error": str(e)}
        if self._nokia and device in (self._nokia.host, "nokia", "sros"):
            try:
                facts = self._nokia.get_facts()
                facts["device"] = device
                return facts
            except Exception as e:
                return {"device": device, "error": str(e)}
        if self._cambium:
            # Support 'cambium:<device_id>' or 'cambium' to list devices
            if device.startswith("cambium:"):
                dev_id = device.split(":", 1)[1]
                try:
                    data = self._cambium.get_device(dev_id)
                    return {"device": device, **data}
                except Exception as e:
                    return {"device": device, "error": str(e)}
            if device == "cambium":
                try:
                    data = self._cambium.list_devices()
                    return {"device": device, **data}
                except Exception as e:
                    return {"device": device, "error": str(e)}
        # Fallback stub or simulation
        if os.getenv("SIMULATION_MODE", "0") == "1" or device.startswith("sim-"):
            return self._simulate_facts(device)
        return {"device": device, "note": "stubbed facts; integrate NAPALM/NETCONF/gNMI"}

    def check_interface_status(self, device: str, interface: str) -> Dict[str, Any]:
        if self._cisco and device in (self._cisco.host, "cisco"):
            try:
                data = self._cisco.get_interfaces()
                info = data.get(interface) or {}
                return {"device": device, "interface": interface, **info}
            except Exception as e:  # pragma: no cover
                return {"device": device, "interface": interface, "error": str(e)}
        if self._juniper and device in (self._juniper.host, "junos", "juniper"):
            try:
                data = self._juniper.get_interfaces()
                info = data.get(interface) or {}
                return {"device": device, "interface": interface, **info}
            except Exception as e:
                return {"device": device, "interface": interface, "error": str(e)}
        if self._nokia and device in (self._nokia.host, "nokia", "sros"):
            try:
                data = self._nokia.get_interfaces()
                info = data.get(interface) or {}
                return {"device": device, "interface": interface, **info}
            except Exception as e:
                return {"device": device, "interface": interface, "error": str(e)}
        if self._cambium and device.startswith("cambium:"):
            dev_id = device.split(":", 1)[1]
            try:
                info = self._cambium.get_interface_status(dev_id, interface)
                if isinstance(info, dict):
                    return {"device": device, "interface": interface, **info}
                return {"device": device, "interface": interface, "data": info}
            except Exception as e:
                return {"device": device, "interface": interface, "error": str(e)}
        if os.getenv("SIMULATION_MODE", "0") == "1" or device.startswith("sim-"):
            return self._simulate_interfaces(device, interface)
        return {"device": device, "interface": interface, "note": "stubbed"}

    def propose_change_plan(self, target: str, context: Dict[str, Any] | None = None, dry_run: bool = True) -> Dict[str, Any]:
        if self._cisco and target.startswith("cisco:"):
            candidate = target.split("cisco:", 1)[1].strip()
            return self._cisco.plan_config(candidate=candidate, dry_run=dry_run)
        if self._juniper and target.startswith("junos:"):
            candidate = target.split("junos:", 1)[1].strip()
            return self._juniper.plan_config(candidate=candidate, dry_run=dry_run)
        if self._nokia and target.startswith("nokia:"):
            candidate = target.split("nokia:", 1)[1].strip()
            return self._nokia.plan_config(candidate=candidate, dry_run=dry_run)
        return {
            "target": target,
            "dry_run": dry_run,
            "pre_checks": ["Confirm state", "Validate redundancy", "Check approvals"],
            "steps": ["Render config", "Simulate", "Stage", "Apply w/ rollback timer", "Validate"],
            "risks": ["Protocol reconvergence", "ACL impact"],
            "rollback": ["Restore snapshot", "Verify health"],
            "evidence": context or {},
        }

    def get_lldp_neighbors(self, device: str) -> Dict[str, Any]:
        if self._cisco and device in (self._cisco.host, "cisco"):
            try:
                # Assuming CiscoTools has get_lldp_neighbors or we add it
                # For now, let's simulate or fail
                pass 
            except Exception:
                pass
        
        if os.getenv("SIMULATION_MODE", "0") == "1" or device.startswith("sim-"):
            return self._simulate_lldp(device)
        return {"device": device, "note": "LLDP not implemented or device unreachable"}

    def _simulate_facts(self, device: str) -> Dict[str, Any]:
        import random
        vendors = ["Cisco", "Juniper", "Arista"]
        return {
            "hostname": device,
            "vendor": random.choice(vendors),
            "model": "vRouter-X",
            "os_version": "17.3.1",
            "serial_number": f"SN{random.randint(10000,99999)}",
            "uptime": random.randint(1000, 1000000),
            "interface_list": ["GigabitEthernet1", "GigabitEthernet2", "Loopback0"]
        }

    def _simulate_interfaces(self, device: str, interface: str) -> Dict[str, Any]:
        import random
        return {
            "is_up": True,
            "is_enabled": True,
            "description": f"Link to Core from {device}",
            "last_flapped": float(random.randint(1000, 50000)),
            "speed": 1000,
            "mac_address": "00:11:22:33:44:55"
        }

    def _simulate_lldp(self, device: str) -> Dict[str, Any]:
        return {
            "GigabitEthernet1": [
                {"hostname": "core-switch-01", "port": "TenGig0/1", "chassis_id": "aa:bb:cc:dd:ee:ff"}
            ]
        }
