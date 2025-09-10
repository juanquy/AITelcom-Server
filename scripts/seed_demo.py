from __future__ import annotations

import os
import random
from datetime import datetime, timedelta, timezone

os.environ.setdefault("PYTHONPATH", ".")

from services.server.db import (
    get_engine,
    ZabbixEventModel,
    SandvineMetricModel,
    InterfaceStatsModel,
    SyntheticProbeModel,
    FlowSummaryModel,
    AsnRegistryModel,
    Base,
)
from sqlalchemy.orm import Session


def seed():
    now = datetime.now(timezone.utc)
    engine = get_engine()
    Base.metadata.create_all(engine)

    with Session(engine) as s:
        # Clear recent demo data (last 2 hours) to avoid unbounded growth during dev
        try:
            s.execute("DELETE FROM zabbix_events WHERE ts >= :t", {"t": now - timedelta(hours=2)})
            s.execute("DELETE FROM sandvine_metrics WHERE ts >= :t", {"t": now - timedelta(hours=2)})
            s.execute("DELETE FROM interface_stats WHERE ts >= :t", {"t": now - timedelta(hours=2)})
            s.execute("DELETE FROM synthetic WHERE ts >= :t", {"t": now - timedelta(hours=2)})
            s.execute("DELETE FROM flow_summary WHERE ts >= :t", {"t": now - timedelta(hours=2)})
        except Exception:
            pass

        # ASN registry entries for nicer labels
        for asn, name in [(15169, "Google"), (13335, "Cloudflare"), (8075, "Microsoft"), (32934, "Meta")]:
            obj = s.get(AsnRegistryModel, asn)
            if obj is None:
                s.add(AsnRegistryModel(asn=asn, name=name))

        # Zabbix events (some active/inactive)
        for i in range(8):
            s.add(
                ZabbixEventModel(
                    device_id=f"edge-r{i%3+1}",
                    problem=random.choice(["Interface errors", "High CPU", "Link down", "Temperature high"]),
                    severity=random.choice(["warning", "average", "high", "disaster"]),
                    status=random.choice(["OK", "PROBLEM"]),
                    ts=now - timedelta(minutes=random.randint(0, 90)),
                )
            )

        # Sandvine metrics (every minute, 60m)
        for m in range(60):
            ts = now - timedelta(minutes=60 - m)
            base_bps = 5e8 + 1e8 * random.random()  # 0.5–0.6 Gbps
            s.add(
                SandvineMetricModel(
                    device_id="sv-01",
                    ts=ts,
                    traffic_bps=base_bps,
                    latency_ms=10 + 5 * random.random(),
                    packet_loss=0.1 * random.random(),
                )
            )

        # Interface stats for two devices, few interfaces
        for m in range(60):
            ts = now - timedelta(minutes=60 - m)
            for dev in ("edge-r1", "edge-r2"):
                for ifn in ("xe-0/0/0", "xe-0/0/1"):
                    in_bps = 2e8 + 5e7 * random.random()
                    out_bps = 1.5e8 + 5e7 * random.random()
                    s.add(
                        InterfaceStatsModel(
                            device_id=dev,
                            if_name=ifn,
                            ts=ts,
                            in_bps=in_bps,
                            out_bps=out_bps,
                            in_err=100 * random.random(),
                            out_err=100 * random.random(),
                            in_disc=50 * random.random(),
                            out_disc=50 * random.random(),
                            util_pct=100 * (in_bps + out_bps) / 1e9,
                        )
                    )

        # Synthetic probes (availability)
        for m in range(60):
            ts = now - timedelta(minutes=60 - m)
            for tgt in ("8.8.8.8", "1.1.1.1", "example.com"):
                s.add(
                    SyntheticProbeModel(
                        target=tgt,
                        ts=ts,
                        rtt_ms=15 + 10 * random.random(),
                        jitter_ms=2 + 2 * random.random(),
                        loss_pct=0.2 * random.random(),
                        status=random.choice(["up", "up", "up", "down"]),
                    )
                )

        # Flow summaries (app->ASN, in/out)
        for m in range(60):
            ts = now - timedelta(minutes=60 - m)
            for app in ("tcp/443", "tcp/80", "udp/53"):
                for pair in [(15169, 13335), (13335, 15169), (8075, 32934)]:
                    s.add(
                        FlowSummaryModel(
                            ts=ts,
                            site_id=random.choice(["core", "edge", "metro"]),
                            src_asn=pair[0],
                            dst_asn=pair[1],
                            app=app,
                            bytes=5e8 * random.random(),
                            packets=1e5 * random.random(),
                            direction=random.choice(["in", "out"]),
                        )
                    )

        s.commit()


if __name__ == "__main__":
    seed()
    print("Seeded demo data for last 60 minutes.")

