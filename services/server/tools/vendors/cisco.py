from typing import Dict, Any
from contextlib import contextmanager

from tenacity import retry, stop_after_attempt, wait_fixed


@contextmanager
def _maybe_napalm_driver(host: str, username: str, password: str):
    try:
        from napalm import get_network_driver  # type: ignore
    except Exception as e:  # pragma: no cover
        raise RuntimeError(
            "NAPALM not installed. Build with plugins or install requirements.plugins.txt"
        ) from e

    driver = get_network_driver("ios")
    device = driver(hostname=host, username=username, password=password, optional_args={})
    device.open()
    try:
        yield device
    finally:
        device.close()


class CiscoTools:
    def __init__(self, host: str, username: str, password: str) -> None:
        self.host = host
        self.username = username
        self.password = password

    @retry(stop=stop_after_attempt(3), wait=wait_fixed(1))
    def get_facts(self) -> Dict[str, Any]:
        with _maybe_napalm_driver(self.host, self.username, self.password) as dev:
            return dev.get_facts()

    @retry(stop=stop_after_attempt(3), wait=wait_fixed(1))
    def get_interfaces(self) -> Dict[str, Any]:
        with _maybe_napalm_driver(self.host, self.username, self.password) as dev:
            return dev.get_interfaces()

    def plan_config(self, candidate: str, dry_run: bool = True) -> Dict[str, Any]:
        # Do not push config; return a plan
        return {
            "target": self.host,
            "dry_run": dry_run,
            "candidate": candidate,
            "pre_checks": ["backup running-config", "check redundancy/HSRP/VRRP state"],
            "apply": ["lock device", "load merge config", "commit with timer"],
            "rollback": ["load previous config", "verify health"],
        }

