from __future__ import annotations

import os
from datetime import datetime
from typing import Iterable, List

from sqlalchemy import create_engine, Integer, String, Float, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session


class Base(DeclarativeBase):
    pass


class ZabbixEventModel(Base):
    __tablename__ = "zabbix_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(255), index=True)
    problem: Mapped[str] = mapped_column(String(1024))
    severity: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(64))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class SandvineMetricModel(Base):
    __tablename__ = "sandvine_metrics"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(255), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    traffic_bps: Mapped[float] = mapped_column(Float)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    packet_loss: Mapped[float | None] = mapped_column(Float, nullable=True)


_engine = None


def get_engine():
    global _engine
    if _engine is None:
        url = os.getenv("DATABASE_URL", "sqlite:///data/app.db")
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        _engine = create_engine(url, future=True, echo=False, connect_args=connect_args)
    return _engine


def init_db() -> None:
    engine = get_engine()
    Base.metadata.create_all(engine)


def save_zabbix_events(items: Iterable[dict]) -> int:
    engine = get_engine()
    with Session(engine) as s:
        s.add_all(ZabbixEventModel(**it) for it in items)
        s.commit()
    return len(list(items))


def save_sandvine_metrics(items: Iterable[dict]) -> int:
    engine = get_engine()
    with Session(engine) as s:
        s.add_all(SandvineMetricModel(**it) for it in items)
        s.commit()
    return len(list(items))


def recent_zabbix(limit: int = 100) -> List[dict]:
    engine = get_engine()
    with Session(engine) as s:
        q = s.query(ZabbixEventModel).order_by(ZabbixEventModel.ts.desc()).limit(limit)
        out = []
        for r in q.all():
            out.append(
                {
                    "device_id": r.device_id,
                    "problem": r.problem,
                    "severity": r.severity,
                    "status": r.status,
                    "ts": r.ts.isoformat(),
                }
            )
        return out


def recent_sandvine(limit: int = 100) -> List[dict]:
    engine = get_engine()
    with Session(engine) as s:
        q = s.query(SandvineMetricModel).order_by(SandvineMetricModel.ts.desc()).limit(limit)
        out = []
        for r in q.all():
            out.append(
                {
                    "device_id": r.device_id,
                    "ts": r.ts.isoformat(),
                    "traffic_bps": r.traffic_bps,
                    "latency_ms": r.latency_ms,
                    "packet_loss": r.packet_loss,
                }
            )
        return out

