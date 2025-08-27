import os
import yaml
from typing import Dict, List


_CATS: Dict[str, List[str]] = {}


def load_apps_config(path: str) -> None:
    global _CATS
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f) or {}
        _CATS = data.get('categories', {}) or {}
    except FileNotFoundError:
        _CATS = {}


def app_to_category(app: str) -> str:
    # app in form 'tcp/443' or 'udp/53' or any string
    a = (app or '').lower().strip()
    for cat, lst in (_CATS or {}).items():
        for item in lst or []:
            if a == str(item).lower().strip():
                return cat
    # simple fallbacks
    if a in ("tcp/80", "tcp/443"): return "web"
    if a in ("udp/53",): return "dns"
    if a in ("udp/123",): return "ntp"
    return "other"

