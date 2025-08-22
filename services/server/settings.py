import json
import os
from dataclasses import dataclass, asdict
from typing import Any, Dict


DEFAULT_PATH = os.getenv("SETTINGS_PATH", os.path.join(os.getcwd(), "data", "config.json"))


@dataclass
class ZabbixMapping:
    device_id: str = "host"
    problem: str = "name"
    severity: str = "severity"
    status: str = "status"
    ts: str = "ts"
    date: str = "date"
    time: str = "time"


@dataclass
class SandvineMapping:
    device_id: str = "device_id"
    ts: str = "ts"
    traffic_bps: str = "traffic_bps"
    latency_ms: str = "latency_ms"
    packet_loss: str = "packet_loss"


@dataclass
class Settings:
    admin_ui_token: str = ""
    zabbix_token: str = ""
    sandvine_token: str = ""
    zabbix_mapping: ZabbixMapping = ZabbixMapping()
    sandvine_mapping: SandvineMapping = SandvineMapping()


def _ensure_dir(path: str) -> None:
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)


def load_settings(path: str = DEFAULT_PATH) -> Settings:
    # Start from env defaults for tokens
    base = Settings(
        admin_ui_token=os.getenv("ADMIN_UI_TOKEN", ""),
        zabbix_token=os.getenv("ZABBIX_WEBHOOK_TOKEN", ""),
        sandvine_token=os.getenv("SANDVINE_INGEST_TOKEN", ""),
    )
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Merge
        base.admin_ui_token = data.get("admin_ui_token", base.admin_ui_token)
        base.zabbix_token = data.get("zabbix_token", base.zabbix_token)
        base.sandvine_token = data.get("sandvine_token", base.sandvine_token)
        if "zabbix_mapping" in data:
            base.zabbix_mapping = ZabbixMapping(**data["zabbix_mapping"])  # type: ignore
        if "sandvine_mapping" in data:
            base.sandvine_mapping = SandvineMapping(**data["sandvine_mapping"])  # type: ignore
    except FileNotFoundError:
        pass
    return base


def save_settings(settings: Settings, path: str = DEFAULT_PATH) -> None:
    _ensure_dir(path)
    payload: Dict[str, Any] = {
        "admin_ui_token": settings.admin_ui_token,
        "zabbix_token": settings.zabbix_token,
        "sandvine_token": settings.sandvine_token,
        "zabbix_mapping": asdict(settings.zabbix_mapping),
        "sandvine_mapping": asdict(settings.sandvine_mapping),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

