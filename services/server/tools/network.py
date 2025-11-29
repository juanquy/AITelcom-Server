from typing import Dict, Any, Optional
import os

from ..config import (
    load_cisco_from_env,
    load_juniper_from_env,
    load_nokia_from_env,
    load_cambium_from_env,
    load_calix_cloud_from_env,
    load_calix_cms_from_env,
    load_calix_smx_from_env,
)
from .vendors.cisco import CiscoTools
from .vendors.juniper import JuniperTools
from .vendors.nokia import NokiaSROSTools
from .vendors.cambium import CambiumTools
from .vendors.calix import CalixTools, CalixCloudConfig, CalixCMSConfig, CalixSMxConfig


class NetworkTools:
    def __init__(self, settings=None) -> None:
        # In production, inject Nornir/NAPALM/pyATS sessions and inventory here
        self._cisco: Optional[CiscoTools] = None
        self._juniper: Optional[JuniperTools] = None
        self._nokia: Optional[NokiaSROSTools] = None
        self._cambium: Optional[CambiumTools] = None
        self._calix: Optional[CalixTools] = None
        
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
        
        # Cambium: Check DB settings first, then env vars
        cambium_base_url = None
        cambium_api_token = None
        if settings and hasattr(settings, 'cambium_base_url') and settings.cambium_base_url:
            cambium_base_url = settings.cambium_base_url
            cambium_api_token = settings.cambium_api_token
        else:
            cambium_cfg = load_cambium_from_env()
            cambium_base_url = cambium_cfg.base_url
            cambium_api_token = cambium_cfg.api_token
        
        if cambium_base_url and cambium_api_token:
            self._cambium = CambiumTools(
                base_url=cambium_base_url,
                api_token=cambium_api_token,
            )
        
        # Initialize Calix tools: Check DB settings first, then env vars
        cloud_config = None
        cms_config = None
        smx_config = None
        
        if settings and hasattr(settings, 'calix_platform') and settings.calix_platform:
            # Load from DB settings
            if settings.calix_platform == 'cloud' and settings.calix_cloud_client_id and settings.calix_cloud_client_secret and settings.calix_cloud_base_url:
                cloud_config = CalixCloudConfig(
                    base_url=settings.calix_cloud_base_url,
                    client_id=settings.calix_cloud_client_id,
                    client_secret=settings.calix_cloud_client_secret,
                )
            elif settings.calix_platform == 'cms' and settings.calix_cms_username and settings.calix_cms_password and settings.calix_cms_base_url:
                cms_config = CalixCMSConfig(
                    base_url=settings.calix_cms_base_url,
                    username=settings.calix_cms_username,
                    password=settings.calix_cms_password,
                )
            elif settings.calix_platform == 'smx' and settings.calix_smx_api_token and settings.calix_smx_base_url:
                smx_config = CalixSMxConfig(
                    base_url=settings.calix_smx_base_url,
                    api_token=settings.calix_smx_api_token,
                )
        else:
            # Fall back to environment variables
            calix_cloud_cfg = load_calix_cloud_from_env()
            calix_cms_cfg = load_calix_cms_from_env()
            calix_smx_cfg = load_calix_smx_from_env()
            
            if calix_cloud_cfg.base_url and calix_cloud_cfg.client_id and calix_cloud_cfg.client_secret:
                cloud_config = CalixCloudConfig(
                    base_url=calix_cloud_cfg.base_url,
                    client_id=calix_cloud_cfg.client_id,
                    client_secret=calix_cloud_cfg.client_secret,
                    org_id=calix_cloud_cfg.org_id,
                )
            
            if calix_cms_cfg.base_url and calix_cms_cfg.username and calix_cms_cfg.password:
                cms_config = CalixCMSConfig(
                    base_url=calix_cms_cfg.base_url,
                    username=calix_cms_cfg.username,
                    password=calix_cms_cfg.password,
                    snmp_community=calix_cms_cfg.snmp_community,
                )
            
            if calix_smx_cfg.base_url and calix_smx_cfg.api_token:
                smx_config = CalixSMxConfig(
                    base_url=calix_smx_cfg.base_url,
                    api_token=calix_smx_cfg.api_token,
                )
        
        # Initialize CalixTools if at least one platform is configured
        if cloud_config or cms_config or smx_config:
            self._calix = CalixTools(
                cloud_config=cloud_config,
                cms_config=cms_config,
                smx_config=smx_config,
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
        
        if self._calix:
            # Support 'calix:<device_id>', 'calix-cloud:<device_id>', 'calix-cms:<device_id>', 'calix-smx:<device_id>'
            if device.startswith("calix-cloud:"):
                dev_id = device.split(":", 1)[1]
                try:
                    data = self._calix.get_device(dev_id, platform="cloud")
                    return {"device": device, **data}
                except Exception as e:
                    return {"device": device, "error": str(e)}
            elif device.startswith("calix-cms:"):
                dev_id = device.split(":", 1)[1]
                try:
                    data = self._calix.get_device(dev_id, platform="cms")
                    return {"device": device, **data}
                except Exception as e:
                    return {"device": device, "error": str(e)}
            elif device.startswith("calix-smx:"):
                dev_id = device.split(":", 1)[1]
                try:
                    data = self._calix.get_device(dev_id, platform="smx")
                    return {"device": device, **data}
                except Exception as e:
                    return {"device": device, "error": str(e)}
            elif device.startswith("calix:"):
                dev_id = device.split(":", 1)[1]
                try:
                    data = self._calix.get_device(dev_id)
                    return {"device": device, **data}
                except Exception as e:
                    return {"device": device, "error": str(e)}
            elif device == "calix":
                try:
                    data = self._calix.list_devices()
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
        
        if self._calix and device.startswith("calix"):
            # Extract device ID from prefix
            if ":" in device:
                dev_id = device.split(":", 1)[1]
            else:
                dev_id = device
            try:
                info = self._calix.get_interface_status(dev_id, interface)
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
