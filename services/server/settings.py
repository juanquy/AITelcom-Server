import json
import os
from dataclasses import dataclass, asdict, field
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
    zabbix_url: str = ""
    zabbix_api_token: str = ""
    sandvine_token: str = ""
    zabbix_mapping: ZabbixMapping = field(default_factory=ZabbixMapping)
    sandvine_mapping: SandvineMapping = field(default_factory=SandvineMapping)
    # LLM non-secret knobs (editable via UI)
    llm_provider: str = "ollama"
    llm_base_url: str | None = "http://localhost:11434"
    llm_model: str = "llama3.1:8b"
    llm_max_tokens: int | None = None
    llm_temperature: float | None = None
    # Logging knobs
    log_format: str | None = None  # text | json
    log_level: str | None = None   # DEBUG|INFO|WARNING|ERROR|CRITICAL
    # Speech services
    stt_base_url: str | None = None
    tts_base_url: str | None = None


def _ensure_dir(path: str) -> None:
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)


def load_settings(path: str = DEFAULT_PATH) -> Settings:
    # Start from env defaults for tokens
    base = Settings(
        admin_ui_token=os.getenv("ADMIN_UI_TOKEN", ""),
        zabbix_token=os.getenv("ZABBIX_WEBHOOK_TOKEN", ""),
        zabbix_url=os.getenv("ZABBIX_URL", ""),
        zabbix_api_token=os.getenv("ZABBIX_API_TOKEN", ""),
        sandvine_token=os.getenv("SANDVINE_INGEST_TOKEN", ""),
        # Prefer env as initial defaults for LLM knobs
        llm_provider=os.getenv("LLM_PROVIDER"),
        llm_base_url=os.getenv("LLM_BASE_URL"),
        llm_model=os.getenv("LLM_MODEL"),
        llm_max_tokens=int(os.getenv("LLM_MAX_TOKENS", "0")) or None,
        llm_temperature=float(os.getenv("LLM_TEMPERATURE", "0") or 0) or None,
        log_format=os.getenv("LOG_FORMAT"),
        log_level=os.getenv("LOG_LEVEL"),
        stt_base_url=os.getenv("STT_BASE_URL"),
        tts_base_url=os.getenv("TTS_BASE_URL"),
    )
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Merge
        base.admin_ui_token = data.get("admin_ui_token", base.admin_ui_token)
        base.zabbix_token = data.get("zabbix_token", base.zabbix_token)
        base.zabbix_url = data.get("zabbix_url", base.zabbix_url)
        base.zabbix_api_token = data.get("zabbix_api_token", base.zabbix_api_token)
        base.sandvine_token = data.get("sandvine_token", base.sandvine_token)
        if "zabbix_mapping" in data:
            base.zabbix_mapping = ZabbixMapping(**data["zabbix_mapping"])  # type: ignore
        if "sandvine_mapping" in data:
            base.sandvine_mapping = SandvineMapping(**data["sandvine_mapping"])  # type: ignore
        # LLM knobs (optional in file)
        base.llm_provider = data.get("llm_provider", base.llm_provider)
        base.llm_base_url = data.get("llm_base_url", base.llm_base_url)
        base.llm_model = data.get("llm_model", base.llm_model)
        if "llm_max_tokens" in data:
            try:
                base.llm_max_tokens = int(data["llm_max_tokens"]) if data["llm_max_tokens"] is not None else None
            except Exception:
                pass
        if "llm_temperature" in data:
            try:
                base.llm_temperature = float(data["llm_temperature"]) if data["llm_temperature"] is not None else None
            except Exception:
                pass
        # Logging knobs
        base.log_format = data.get("log_format", base.log_format)
        base.log_level = data.get("log_level", base.log_level)
        # Speech services
        base.stt_base_url = data.get("stt_base_url", base.stt_base_url)
        base.tts_base_url = data.get("tts_base_url", base.tts_base_url)
    except FileNotFoundError:
        pass
    return base


def save_settings(settings: Settings, path: str = DEFAULT_PATH) -> None:
    _ensure_dir(path)
    payload: Dict[str, Any] = {
        "admin_ui_token": settings.admin_ui_token,
        "zabbix_token": settings.zabbix_token,
        "zabbix_url": settings.zabbix_url,
        "zabbix_api_token": settings.zabbix_api_token,
        "sandvine_token": settings.sandvine_token,
        "zabbix_mapping": asdict(settings.zabbix_mapping),
        "sandvine_mapping": asdict(settings.sandvine_mapping),
        "llm_provider": settings.llm_provider,
        "llm_base_url": settings.llm_base_url,
        "llm_model": settings.llm_model,
        "llm_max_tokens": settings.llm_max_tokens,
        "llm_temperature": settings.llm_temperature,
        "log_format": settings.log_format,
        "log_level": settings.log_level,
        "stt_base_url": settings.stt_base_url,
        "tts_base_url": settings.tts_base_url,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
