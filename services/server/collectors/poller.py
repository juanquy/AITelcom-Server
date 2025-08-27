import os
import time
import datetime as dt
from typing import Any, Dict, List

import yaml
from sqlalchemy.orm import Session

from ..db import (
    get_engine,
    DeviceHealthModel,
    InterfaceStatsModel,
)


def load_devices(config_path: str) -> List[Dict[str, Any]]:
    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("devices", [])


def poll_device(dev: Dict[str, Any]) -> Dict[str, Any]:
    driver = dev.get("driver", "")
    host = dev.get("hostname") or dev.get("host")
    username = dev.get("username")
    password = dev.get("password")
    optional_args = dev.get("optional_args", {})
    name = dev.get("name", host)

    try:
        from napalm import get_network_driver

        drv = get_network_driver(driver)
        conn = drv(hostname=host, username=username, password=password, optional_args=optional_args)
        conn.open()
        facts = conn.get_facts()
        env = conn.get_environment()
        intf = conn.get_interfaces_counters()
        try:
            if_info = conn.get_interfaces()
        except Exception:
            if_info = {}
        # BGP neighbors (optional)
        try:
            bgp = conn.get_bgp_neighbors()
        except Exception:
            bgp = {}
        conn.close()
    except Exception as e:
        return {"error": str(e), "name": name}

    return {"name": name, "facts": facts, "environment": env, "interfaces": intf, "if_info": if_info, "bgp": bgp}


def write_results(results: List[Dict[str, Any]]) -> None:
    engine = get_engine()
    now = dt.datetime.now(dt.timezone.utc)
    with Session(engine) as s:
        for r in results:
            if "error" in r:
                continue
            name = r["name"]
            env = r.get("environment", {})
            # Device health
            try:
                cpu = None
                mem = None
                temp = None
                if isinstance(env.get("cpu"), dict):
                    vals = [v for v in env["cpu"].values() if isinstance(v, (int, float))]
                    cpu = sum(vals) / len(vals) if vals else None
                if isinstance(env.get("memory"), dict):
                    mem_used = env["memory"].get("used_ram")
                    mem_total = env["memory"].get("available_ram")
                    if mem_used and mem_total:
                        mem = float(mem_used) / float(mem_total) * 100.0
                if isinstance(env.get("temperature"), dict):
                    temps = [v.get("temperature") for v in env["temperature"].values() if isinstance(v, dict) and v.get("temperature") is not None]
                    temp = sum(temps) / len(temps) if temps else None
                s.add(DeviceHealthModel(device_id=name, ts=now, cpu_pct=cpu, mem_pct=mem, temp_c=temp))
            except Exception:
                pass
            # Interfaces
            intf = r.get("interfaces", {}) or {}
            if_info = r.get("if_info", {}) or {}
            for if_name, vals in intf.items():
                try:
                    in_bps = float(vals.get("rx_rate", 0.0))
                    out_bps = float(vals.get("tx_rate", 0.0))
                    in_err = float(vals.get("rx_errors", 0.0))
                    out_err = float(vals.get("tx_errors", 0.0))
                    in_disc = float(vals.get("rx_discards", 0.0))
                    out_disc = float(vals.get("tx_discards", 0.0))
                    util = None
                    info = if_info.get(if_name) if isinstance(if_info, dict) else None
                    speed = None
                    if isinstance(info, dict):
                        speed = info.get("speed")  # Mbps on some platforms
                        if speed:
                            try:
                                cap_bps = float(speed) * 1_000_000.0
                                util = (in_bps + out_bps) / cap_bps * 100.0 if cap_bps > 0 else None
                            except Exception:
                                util = None
                    s.add(
                        InterfaceStatsModel(
                            device_id=name,
                            if_name=if_name,
                            ts=now,
                            in_bps=in_bps,
                            out_bps=out_bps,
                            in_err=in_err,
                            out_err=out_err,
                            in_disc=in_disc,
                            out_disc=out_disc,
                            util_pct=util,
                        )
                    )
                except Exception:
                    continue
        s.commit()
    # Routing state (BGP only, for now)
    with Session(engine) as s:
        for r in results:
            if "error" in r:
                continue
            name = r["name"]
            bgp = r.get("bgp") or {}
            try:
                peers = bgp.get("peers") if isinstance(bgp, dict) and "peers" in bgp else bgp
                if isinstance(peers, dict):
                    for neigh, data in peers.items():
                        is_up = data.get("is_up") if isinstance(data, dict) else None
                        routes = data.get("address_family", {}) if isinstance(data, dict) else {}
                        rin = None
                        rout = None
                        if isinstance(routes, dict):
                            # Sum per-AFI/SAFI for rough counts
                            rin = sum([af.get("received_prefixes", 0) for af in routes.values() if isinstance(af, dict)])
                            rout = sum([af.get("sent_prefixes", 0) for af in routes.values() if isinstance(af, dict)])
                        s.add(
                            RoutingStateModel(
                                ts=now,
                                device_id=name,
                                proto="bgp",
                                neighbor=str(neigh),
                                state="up" if is_up else "down",
                                routes_in=rin,
                                routes_out=rout,
                            )
                        )
                s.commit()
            except Exception:
                pass


def run_once(config_path: str) -> None:
    devices = load_devices(config_path)
    results = []
    for d in devices:
        results.append(poll_device(d))
    write_results(results)


def run_loop(config_path: str, interval_sec: int = 60) -> None:
    while True:
        run_once(config_path)
        time.sleep(max(10, interval_sec))


if __name__ == "__main__":
    cfg = os.getenv("DEVICE_CONFIG", os.path.join(os.getcwd(), "data", "devices.yaml"))
    interval = int(os.getenv("POLL_INTERVAL_SEC", "60"))
    run_loop(cfg, interval)
