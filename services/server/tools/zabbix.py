from typing import Dict, Any, List
from ..integrations.zabbix_client import ZabbixClient
from ..settings import load_settings

class ZabbixTool:
    def __init__(self):
        self.settings = load_settings()
        self.client = None
        if self.settings.zabbix_url and self.settings.zabbix_api_token:
            self.client = ZabbixClient(self.settings.zabbix_url, self.settings.zabbix_api_token)

    def get_active_problems(self) -> Dict[str, Any]:
        """
        Fetch active problems (severity >= Average) from Zabbix.
        """
        if not self.client:
            return {"error": "Zabbix API not configured"}
        try:
            problems = self.client.get_active_problems()
            return {"problems": problems, "count": len(problems)}
        except Exception as e:
            return {"error": str(e)}

    def get_host_problems(self, host: str) -> Dict[str, Any]:
        """
        Fetch problems for a specific host.
        """
        if not self.client:
            return {"error": "Zabbix API not configured"}
        try:
            problems = self.client.get_host_problems(host)
            return {"host": host, "problems": problems}
        except Exception as e:
            return {"error": str(e)}

    def check_item(self, host: str, key: str) -> Dict[str, Any]:
        """
        Check the last value of an item on a host.
        """
        if not self.client:
            return {"error": "Zabbix API not configured"}
        try:
            items = self.client.get_item_value(host, key)
            return {"host": host, "key": key, "items": items}
        except Exception as e:
            return {"error": str(e)}

    def check_history(self, item_ids: List[str], limit: int = 10) -> Dict[str, Any]:
        """
        Fetch recent history for items.
        """
        if not self.client:
            return {"error": "Zabbix API not configured"}
        try:
            history = self.client.get_history(item_ids, limit=limit)
            return {"item_ids": item_ids, "history": history}
        except Exception as e:
            return {"error": str(e)}
