from typing import Dict, Any, Optional

import httpx


class CambiumTools:
    def __init__(self, base_url: str, api_token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_token = api_token

    def _headers(self) -> Dict[str, str]:
        return {"Authorization": f"Bearer {self.api_token}"}

    def get_device(self, device_id: str) -> Dict[str, Any]:
        url = f"{self.base_url}/api/v1/devices/{device_id}"
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers())
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()

    def list_devices(self, limit: int = 20) -> Dict[str, Any]:
        url = f"{self.base_url}/api/v1/devices?limit={limit}"
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers())
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            return r.json()

    def get_interface_status(self, device_id: str, interface: Optional[str] = None) -> Dict[str, Any]:
        # Placeholder; actual endpoint depends on cnMaestro version
        url = f"{self.base_url}/api/v1/devices/{device_id}/interfaces"
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, headers=self._headers())
            if r.status_code >= 400:
                return {"error": f"HTTP {r.status_code}", "body": r.text}
            data = r.json()
            if interface:
                for itf in data.get("interfaces", []):
                    if itf.get("name") == interface:
                        return itf
            return data
