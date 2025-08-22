from collections import deque
from typing import Deque, List

from .integrations.zabbix import ZabbixEvent
from .integrations.sandvine import SandvineMetric


MAX_ITEMS = 1000

_zabbix_events: Deque[ZabbixEvent] = deque(maxlen=MAX_ITEMS)
_sandvine_metrics: Deque[SandvineMetric] = deque(maxlen=MAX_ITEMS)


def add_zabbix_events(items: List[ZabbixEvent]) -> int:
    for it in items:
        _zabbix_events.append(it)
    return len(items)


def add_sandvine_metrics(items: List[SandvineMetric]) -> int:
    for it in items:
        _sandvine_metrics.append(it)
    return len(items)


def get_recent_zabbix(limit: int = 100) -> List[ZabbixEvent]:
    return list(_zabbix_events)[-limit:]


def get_recent_sandvine(limit: int = 100) -> List[SandvineMetric]:
    return list(_sandvine_metrics)[-limit:]

