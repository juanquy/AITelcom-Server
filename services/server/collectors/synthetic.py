import os
import time
import datetime as dt
import subprocess
from typing import Any, Dict, List

import yaml
from sqlalchemy.orm import Session

from ..db import get_engine, SyntheticProbeModel


def load_targets(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("targets", [])


def ping_once(host: str, count: int = 1, timeout: int = 1) -> Dict[str, Any]:
    try:
        out = subprocess.run([
            "ping", "-c", str(count), "-w", str(timeout), host
        ], capture_output=True, text=True, check=False)
        ok = (out.returncode == 0)
        rtt = None
        loss = None
        # Parse packet loss and avg rtt
        for line in out.stdout.splitlines():
            if "packet loss" in line:
                try:
                    loss = float(line.split("% packet loss")[0].split(" ")[-1])
                except Exception:
                    pass
            if "rtt min/avg/max" in line or "round-trip min/avg/max" in line:
                try:
                    part = line.split("=")[-1].strip().split("/")
                    rtt = float(part[1])
                except Exception:
                    pass
        return {"status": "up" if ok else "down", "rtt_ms": rtt, "loss_pct": loss}
    except Exception as e:
        return {"status": "down", "error": str(e)}


def run_loop(config_path: str, interval_sec: int = 30) -> None:
    engine = get_engine()
    while True:
        now = dt.datetime.now(dt.timezone.utc)
        try:
            targets = load_targets(config_path)
        except FileNotFoundError:
            targets = []
        rows = []
        for t in targets:
            host = t.get("host") or t.get("target")
            if not host:
                continue
            res = ping_once(host)
            rows.append((host, res))
        with Session(engine) as s:
            for host, res in rows:
                s.add(
                    SyntheticProbeModel(
                        target=host,
                        ts=now,
                        rtt_ms=res.get("rtt_ms"),
                        jitter_ms=None,
                        loss_pct=res.get("loss_pct"),
                        status=res.get("status"),
                    )
                )
            s.commit()
        time.sleep(max(10, interval_sec))

