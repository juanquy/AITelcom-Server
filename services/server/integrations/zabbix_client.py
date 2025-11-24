import httpx
from typing import Any, Dict, List, Optional

class ZabbixClient:
    def __init__(self, url: str, token: str):
        self.url = url.rstrip("/") + "/api_jsonrpc.php"
        self.token = token
        self.id_counter = 1

    def _rpc(self, method: str, params: Dict[str, Any]) -> Any:
        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "auth": self.token,
            "id": self.id_counter,
        }
        self.id_counter += 1
        resp = httpx.post(self.url, json=payload, timeout=5.0)
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            raise Exception(f"Zabbix API Error: {data['error']}")
        return data.get("result")

    def get_active_problems(self) -> List[Dict[str, Any]]:
        """Fetch active problems with severity >= 3 (Average)."""
        return self._rpc("problem.get", {
            "output": "extend",
            "selectAcknowledges": "extend",
            "selectTags": "extend",
            "severities": [3, 4, 5],  # Average and higher
            "sortfield": ["eventid"],
            "sortorder": "DESC",
            "limit": 50
        })

    def get_host_problems(self, host_name: str) -> List[Dict[str, Any]]:
        """Fetch problems for a specific host."""
        hosts = self._rpc("host.get", {"filter": {"host": [host_name]}, "output": ["hostid"]})
        if not hosts:
            return []
        hostid = hosts[0]["hostid"]
        return self._rpc("problem.get", {
            "hostids": hostid,
            "output": "extend",
            "sortfield": ["eventid"],
            "sortorder": "DESC",
            "limit": 20
        })

    def get_item_value(self, host_name: str, key_search: str) -> List[Dict[str, Any]]:
        """Search for items on a host and return their last value."""
        hosts = self._rpc("host.get", {"filter": {"host": [host_name]}, "output": ["hostid"]})
        if not hosts:
            return []
        hostid = hosts[0]["hostid"]
        return self._rpc("item.get", {
            "hostids": hostid,
            "search": {"key_": key_search},
            "output": ["itemid", "name", "key_", "lastvalue", "lastclock", "units"],
            "sortfield": "name"
        })

    def get_history(self, item_ids: List[str], limit: int = 100, time_from: Optional[int] = None, time_till: Optional[int] = None, history_type: int = 3) -> List[Dict[str, Any]]:
        """Fetch history for items. Default history=3 (numeric unsigned)."""
        params = {
            "itemids": item_ids,
            "history": history_type,
            "output": "extend",
            "sortfield": "clock",
            "sortorder": "DESC",
            "limit": limit
        }
        if time_from:
            params["time_from"] = time_from
        if time_till:
            params["time_till"] = time_till
        
        return self._rpc("history.get", params)

    def get_trigger_items(self, trigger_id: str) -> List[Dict[str, Any]]:
        """Fetch items associated with a trigger."""
        triggers = self._rpc("trigger.get", {
            "triggerids": trigger_id,
            "output": ["triggerid", "description"],
            "selectItems": ["itemid", "name", "key_", "lastvalue", "units"]
        })
        if not triggers:
            return []
        return triggers[0].get("items", [])

    def get_all_items(self, limit: int = 500) -> List[Dict[str, Any]]:
        """Fetch all available items with numeric data."""
        return self._rpc("item.get", {
            "output": ["itemid", "name", "key_", "hostid", "value_type", "units"],
            "selectHosts": ["host", "name"],
            "filter": {
                "value_type": [0, 3]  # 0=float, 3=numeric unsigned (chartable types)
            },
            "sortfield": "name",
            "limit": limit
        })
