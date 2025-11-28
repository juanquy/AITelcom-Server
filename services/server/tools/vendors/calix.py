"""
Calix vendor integration supporting three platforms:
- Calix Cloud (REST API with OAuth 2.0)
- Calix CMS (XML NBI + SNMP)
- Calix SMx (REST/JSON API)
"""
from typing import Dict, Any, Optional
import httpx
import xml.etree.ElementTree as ET
from dataclasses import dataclass


@dataclass
class CalixCloudConfig:
    """Configuration for Calix Cloud platform"""
    base_url: str
    client_id: str
    client_secret: str
    org_id: Optional[str] = None
    access_token: Optional[str] = None


@dataclass
class CalixCMSConfig:
    """Configuration for Calix CMS (Management System)"""
    base_url: str
    username: str
    password: str
    snmp_community: Optional[str] = "public"


@dataclass
class CalixSMxConfig:
    """Configuration for Calix SMx (Service Management Connector)"""
    base_url: str
    api_token: str


class CalixCloudClient:
    """
    Client for Calix Cloud REST API with OAuth 2.0 authentication.
    Supports subscriber/device management and traffic insights.
    """
    
    def __init__(self, config: CalixCloudConfig) -> None:
        self.config = config
        self.base_url = config.base_url.rstrip("/")
        self._token: Optional[str] = config.access_token
    
    def _ensure_token(self) -> str:
        """Ensure we have a valid OAuth token"""
        if self._token:
            return self._token
        
        # OAuth 2.0 token acquisition
        token_url = f"{self.base_url}/oauth/token"
        data = {
            "grant_type": "client_credentials",
            "client_id": self.config.client_id,
            "client_secret": self.config.client_secret,
        }
        
        with httpx.Client(timeout=15.0) as client:
            r = client.post(token_url, data=data)
            if r.status_code >= 400:
                raise RuntimeError(f"OAuth token acquisition failed: HTTP {r.status_code}")
            token_data = r.json()
            self._token = token_data.get("access_token")
            return self._token
    
    def _headers(self) -> Dict[str, str]:
        """Generate authorization headers"""
        token = self._ensure_token()
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
    
    def get_device(self, device_id: str) -> Dict[str, Any]:
        """Retrieve device details by ID"""
        url = f"{self.base_url}/api/v1/devices/{device_id}"
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers())
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()
    
    def list_devices(self, limit: int = 50) -> Dict[str, Any]:
        """List all devices in the organization"""
        url = f"{self.base_url}/api/v1/devices"
        params = {"limit": limit}
        if self.config.org_id:
            params["org_id"] = self.config.org_id
        
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers(), params=params)
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()
    
    def get_subscriber_info(self, subscriber_id: str) -> Dict[str, Any]:
        """Get subscriber information"""
        url = f"{self.base_url}/api/v1/subscribers/{subscriber_id}"
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers())
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()
    
    def get_traffic_insights(self, device_id: str, time_range: str = "24h") -> Dict[str, Any]:
        """Retrieve traffic usage insights for a device"""
        url = f"{self.base_url}/api/v1/insights/traffic"
        params = {"device_id": device_id, "range": time_range}
        
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers(), params=params)
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()


class CalixCMSClient:
    """
    Client for Calix CMS (Management System) XML NBI + SNMP.
    Supports device management, alarms, and SNMP queries.
    """
    
    def __init__(self, config: CalixCMSConfig) -> None:
        self.config = config
        self.base_url = config.base_url.rstrip("/")
    
    def _auth(self) -> tuple:
        """Return basic auth tuple"""
        return (self.config.username, self.config.password)
    
    def _xml_request(self, endpoint: str, xml_body: Optional[str] = None) -> Dict[str, Any]:
        """Make an XML NBI request"""
        url = f"{self.base_url}/nbi/{endpoint}"
        headers = {"Content-Type": "application/xml"}
        
        with httpx.Client(timeout=20.0) as client:
            if xml_body:
                r = client.post(url, auth=self._auth(), headers=headers, content=xml_body)
            else:
                r = client.get(url, auth=self._auth(), headers=headers)
            
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            
            # Parse XML response
            try:
                root = ET.fromstring(r.text)
                return self._xml_to_dict(root)
            except ET.ParseError as e:
                return {"error": "XML parse error", "details": str(e), "raw": r.text}
    
    def _xml_to_dict(self, element: ET.Element) -> Dict[str, Any]:
        """Convert XML element to dictionary"""
        result: Dict[str, Any] = {}
        
        # Add attributes
        if element.attrib:
            result["@attributes"] = element.attrib
        
        # Add text content
        if element.text and element.text.strip():
            result["text"] = element.text.strip()
        
        # Add children
        for child in element:
            child_data = self._xml_to_dict(child)
            if child.tag in result:
                # Multiple children with same tag - convert to list
                if not isinstance(result[child.tag], list):
                    result[child.tag] = [result[child.tag]]
                result[child.tag].append(child_data)
            else:
                result[child.tag] = child_data
        
        return result if result else element.text
    
    def get_device_info(self, device_id: str) -> Dict[str, Any]:
        """Query device information via XML NBI"""
        xml_query = f"""<?xml version="1.0" encoding="UTF-8"?>
        <request>
            <get-device>
                <device-id>{device_id}</device-id>
            </get-device>
        </request>"""
        return self._xml_request("devices", xml_query)
    
    def list_managed_devices(self) -> Dict[str, Any]:
        """List all CMS-managed devices"""
        return self._xml_request("devices")
    
    def get_snmp_data(self, device_id: str, oid: str) -> Dict[str, Any]:
        """Query SNMP data for a device"""
        # Note: This uses CMS as SNMP proxy
        url = f"{self.base_url}/snmp/query"
        params = {
            "device": device_id,
            "oid": oid,
            "community": self.config.snmp_community,
        }
        
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, auth=self._auth(), params=params)
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()
    
    def get_alarms(self, device_id: Optional[str] = None) -> Dict[str, Any]:
        """Retrieve active alarms"""
        xml_query = """<?xml version="1.0" encoding="UTF-8"?>
        <request>
            <get-alarms>"""
        
        if device_id:
            xml_query += f"<device-id>{device_id}</device-id>"
        
        xml_query += """
            </get-alarms>
        </request>"""
        
        return self._xml_request("alarms", xml_query)


class CalixSMxClient:
    """
    Client for Calix SMx (Service Management Connector) REST/JSON API.
    Supports AXOS device management, services, and performance monitoring.
    """
    
    def __init__(self, config: CalixSMxConfig) -> None:
        self.config = config
        self.base_url = config.base_url.rstrip("/")
    
    def _headers(self) -> Dict[str, str]:
        """Generate authorization headers"""
        return {
            "Authorization": f"Bearer {self.config.api_token}",
            "Content-Type": "application/json",
        }
    
    def get_device_status(self, device_id: str) -> Dict[str, Any]:
        """Get AXOS device status"""
        url = f"{self.base_url}/api/v1/devices/{device_id}/status"
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers())
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()
    
    def list_services(self, device_id: str) -> Dict[str, Any]:
        """List provisioned services on a device"""
        url = f"{self.base_url}/api/v1/devices/{device_id}/services"
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers())
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()
    
    def get_performance_metrics(self, device_id: str, metric_type: str = "all") -> Dict[str, Any]:
        """Retrieve performance metrics (FCAPS - Performance)"""
        url = f"{self.base_url}/api/v1/devices/{device_id}/metrics"
        params = {"type": metric_type}
        
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers(), params=params)
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()
    
    def get_ont_status(self, device_id: str, ont_id: Optional[str] = None) -> Dict[str, Any]:
        """Get ONT (Optical Network Terminal) status for fiber networks"""
        url = f"{self.base_url}/api/v1/devices/{device_id}/onts"
        if ont_id:
            url += f"/{ont_id}"
        
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers())
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()
    
    def list_devices(self, limit: int = 50) -> Dict[str, Any]:
        """List all SMx-managed devices"""
        url = f"{self.base_url}/api/v1/devices"
        params = {"limit": limit}
        
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers(), params=params)
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()


class CalixTools:
    """
    Unified Calix tools wrapper that auto-detects configured platform
    and routes requests appropriately.
    """
    
    def __init__(
        self,
        cloud_config: Optional[CalixCloudConfig] = None,
        cms_config: Optional[CalixCMSConfig] = None,
        smx_config: Optional[CalixSMxConfig] = None,
    ) -> None:
        self.cloud: Optional[CalixCloudClient] = None
        self.cms: Optional[CalixCMSClient] = None
        self.smx: Optional[CalixSMxClient] = None
        
        if cloud_config:
            self.cloud = CalixCloudClient(cloud_config)
        if cms_config:
            self.cms = CalixCMSClient(cms_config)
        if smx_config:
            self.smx = CalixSMxClient(smx_config)
    
    def get_device(self, device_id: str, platform: Optional[str] = None) -> Dict[str, Any]:
        """
        Get device information. Auto-detects platform or uses specified one.
        
        Args:
            device_id: Device identifier
            platform: Optional platform hint ("cloud", "cms", or "smx")
        """
        if platform == "cloud" and self.cloud:
            return self.cloud.get_device(device_id)
        elif platform == "cms" and self.cms:
            return self.cms.get_device_info(device_id)
        elif platform == "smx" and self.smx:
            return self.smx.get_device_status(device_id)
        
        # Auto-detect: try all available platforms
        errors = []
        
        if self.cloud:
            result = self.cloud.get_device(device_id)
            if "error" not in result:
                return {"platform": "cloud", "data": result}
            errors.append(f"Cloud: {result.get('error')}")
        
        if self.cms:
            result = self.cms.get_device_info(device_id)
            if "error" not in result:
                return {"platform": "cms", "data": result}
            errors.append(f"CMS: {result.get('error')}")
        
        if self.smx:
            result = self.smx.get_device_status(device_id)
            if "error" not in result:
                return {"platform": "smx", "data": result}
            errors.append(f"SMx: {result.get('error')}")
        
        return {"error": "Device not found on any platform", "details": errors}
    
    def list_devices(self, platform: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
        """List devices from specified platform or all platforms"""
        if platform == "cloud" and self.cloud:
            return self.cloud.list_devices(limit)
        elif platform == "cms" and self.cms:
            return self.cms.list_managed_devices()
        elif platform == "smx" and self.smx:
            return self.smx.list_devices(limit)
        
        # Return from all available platforms
        result = {}
        if self.cloud:
            result["cloud"] = self.cloud.list_devices(limit)
        if self.cms:
            result["cms"] = self.cms.list_managed_devices()
        if self.smx:
            result["smx"] = self.smx.list_devices(limit)
        
        return result if result else {"error": "No Calix platform configured"}
    
    def get_interface_status(self, device_id: str, interface: Optional[str] = None) -> Dict[str, Any]:
        """Get interface status (primarily for SMx/AXOS devices)"""
        if self.smx:
            # SMx has the most detailed interface information
            return self.smx.get_device_status(device_id)
        elif self.cms:
            # CMS can provide SNMP-based interface data
            if interface:
                # Query specific interface via SNMP
                oid = f"1.3.6.1.2.1.2.2.1.8"  # ifOperStatus
                return self.cms.get_snmp_data(device_id, oid)
            return self.cms.get_device_info(device_id)
        elif self.cloud:
            return self.cloud.get_device(device_id)
        
        return {"error": "No Calix platform configured for interface queries"}
