from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import Iterable, List

from sqlalchemy import create_engine, Integer, String, Float, DateTime, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session


logger = logging.getLogger(__name__)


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


class DeviceHealthModel(Base):
    __tablename__ = "device_health"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(255), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    cpu_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    mem_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    fan_state: Mapped[str | None] = mapped_column(String(64), nullable=True)
    power_state: Mapped[str | None] = mapped_column(String(64), nullable=True)


class InterfaceStatsModel(Base):
    __tablename__ = "interface_stats"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(255), index=True)
    if_name: Mapped[str] = mapped_column(String(255), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    in_bps: Mapped[float | None] = mapped_column(Float, nullable=True)
    out_bps: Mapped[float | None] = mapped_column(Float, nullable=True)
    in_err: Mapped[float | None] = mapped_column(Float, nullable=True)
    out_err: Mapped[float | None] = mapped_column(Float, nullable=True)
    in_disc: Mapped[float | None] = mapped_column(Float, nullable=True)
    out_disc: Mapped[float | None] = mapped_column(Float, nullable=True)
    util_pct: Mapped[float | None] = mapped_column(Float, nullable=True)


class SyntheticProbeModel(Base):
    __tablename__ = "synthetic"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target: Mapped[str] = mapped_column(String(255), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    rtt_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    jitter_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    loss_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str | None] = mapped_column(String(64), nullable=True)


class IncidentModel(Base):
    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    site_id: Mapped[str] = mapped_column(String(255), index=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    severity: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cause: Mapped[str | None] = mapped_column(String(255), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ChatSessionModel(Base):
    __tablename__ = "chat_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    user_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    context: Mapped[str | None] = mapped_column(String(2048), nullable=True)


class ChatEventModel(Base):
    __tablename__ = "chat_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    session_id: Mapped[int] = mapped_column(Integer, index=True)
    role: Mapped[str] = mapped_column(String(32))
    text: Mapped[str] = mapped_column(String(4096))
    tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ToolRunModel(Base):
    __tablename__ = "tool_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    session_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    tool: Mapped[str] = mapped_column(String(255))
    target: Mapped[str | None] = mapped_column(String(255), nullable=True)
    params: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    result: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)


class RoutingStateModel(Base):
    __tablename__ = "routing_state"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    device_id: Mapped[str] = mapped_column(String(255), index=True)
    proto: Mapped[str] = mapped_column(String(32))  # e.g., bgp, ospf
    neighbor: Mapped[str] = mapped_column(String(255))
    state: Mapped[str] = mapped_column(String(64))  # up/down/idle
    routes_in: Mapped[int | None] = mapped_column(Integer, nullable=True)
    routes_out: Mapped[int | None] = mapped_column(Integer, nullable=True)
    flap_count: Mapped[int | None] = mapped_column(Integer, nullable=True)


class FlowSummaryModel(Base):
    __tablename__ = "flow_summary"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    site_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    src_asn: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dst_asn: Mapped[int | None] = mapped_column(Integer, nullable=True)
    app: Mapped[str | None] = mapped_column(String(255), nullable=True)
    bytes: Mapped[float] = mapped_column(Float)
    packets: Mapped[float | None] = mapped_column(Float, nullable=True)
    direction: Mapped[str | None] = mapped_column(String(16), nullable=True)  # in/out


class AsnRegistryModel(Base):
    __tablename__ = "asn_registry"
    asn: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))


class UserModel(Base):
    """User accounts for authentication and authorization."""
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # For local auth
    username: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)  # bcrypt hash, null for SSO users
    # For SSO auth
    subject: Mapped[str] = mapped_column(String(255), index=True)  # username or SSO subject
    provider: Mapped[str] = mapped_column(String(64), index=True, default="local")  # local, entra
    entra_oid: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True, index=True)  # Entra Object ID
    # Common fields
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(32), default="user")
    is_active: Mapped[bool] = mapped_column(Integer, default=1)  # SQLite doesn't have native boolean
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))



class UserProfileModel(Base):
    __tablename__ = "user_profiles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    locale: Mapped[str | None] = mapped_column(String(32), nullable=True)


class UserPreferenceModel(Base):
    __tablename__ = "user_preferences"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True, unique=True)
    prefs: Mapped[dict] = mapped_column(JSON, default={})


class AuditEventModel(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(128))
    target: Mapped[str | None] = mapped_column(String(255), nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class PendingActionModel(Base):
    __tablename__ = "pending_actions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    tool: Mapped[str] = mapped_column(String(128))
    params: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|approved|denied|executed|error
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class LlmLogModel(Base):
    __tablename__ = "llm_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    provider: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(255))
    duration_ms: Mapped[float] = mapped_column(Float)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(String(255), nullable=True)


class OpticalMetricsModel(Base):
    """Store fiber optic health metrics (DDM/DOM data from SFPs/QSFPs)."""
    __tablename__ = "optical_metrics"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(255), index=True)
    interface_name: Mapped[str] = mapped_column(String(255), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    tx_power_dbm: Mapped[float | None] = mapped_column(Float, nullable=True)  # Transmit power
    rx_power_dbm: Mapped[float | None] = mapped_column(Float, nullable=True)  # Receive power
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    voltage_v: Mapped[float | None] = mapped_column(Float, nullable=True)
    bias_current_ma: Mapped[float | None] = mapped_column(Float, nullable=True)
    sfp_serial: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sfp_vendor: Mapped[str | None] = mapped_column(String(128), nullable=True)


class AnomalyEventModel(Base):
    """Store detected anomalies for AI analysis and operator feedback."""
    __tablename__ = "anomaly_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    device_id: Mapped[str] = mapped_column(String(255), index=True)
    metric_name: Mapped[str] = mapped_column(String(128), index=True)
    anomaly_type: Mapped[str] = mapped_column(String(64))  # spike, drop, drift, pattern_break
    severity: Mapped[str] = mapped_column(String(32))  # info, warning, critical
    baseline_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    actual_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    z_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float] = mapped_column(Float)  # 0.0 - 1.0
    root_cause: Mapped[str | None] = mapped_column(String(1024), nullable=True)  # AI-generated explanation
    recommended_action: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    operator_feedback: Mapped[str | None] = mapped_column(String(32), nullable=True)  # correct, incorrect, false_positive
    correlated_event_ids: Mapped[str | None] = mapped_column(String(512), nullable=True)  # JSON array of related event IDs
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[int | None] = mapped_column(Integer, nullable=True)  # user_id


class BaselineMetricsModel(Base):
    """Store rolling baseline statistics for anomaly detection."""
    __tablename__ = "baseline_metrics"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(255), index=True)
    metric_name: Mapped[str] = mapped_column(String(128), index=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    window_days: Mapped[int] = mapped_column(Integer, default=7)  # Rolling window size
    mean_value: Mapped[float] = mapped_column(Float)
    std_dev: Mapped[float] = mapped_column(Float)
    min_value: Mapped[float] = mapped_column(Float)
    max_value: Mapped[float] = mapped_column(Float)
    p5_value: Mapped[float | None] = mapped_column(Float, nullable=True)  # 5th percentile
    p95_value: Mapped[float | None] = mapped_column(Float, nullable=True)  # 95th percentile
    sample_count: Mapped[int] = mapped_column(Integer)




_engine = None


def get_engine():
    global _engine
    if _engine is None:
        url = os.getenv("DATABASE_URL", "sqlite:///data/app.db")
        # Ensure local SQLite directory exists (e.g., data/)
        if url.startswith("sqlite:///"):
            # Works for both sqlite:///relative.db and sqlite:////absolute.db
            path = url[len("sqlite///"):]
            try:
                d = os.path.dirname(path)
                if d:
                    os.makedirs(d, exist_ok=True)
            except Exception:
                pass
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        _engine = create_engine(url, future=True, echo=False, connect_args=connect_args)
    return _engine


def _ensure_user_username_unique() -> None:
    """Backfill the unique constraint on users.username.

    Base.metadata.create_all() only emits CREATE TABLE for tables that do not
    exist yet - it never ALTERs an existing one. So databases created before
    UserModel.username declared unique=True keep a plain non-unique index, which
    lets two accounts share a username while get_user_by_username().first()
    silently resolves whichever row SQLite happens to return.
    """
    engine = get_engine()
    try:
        with engine.begin() as c:
            dupes = c.exec_driver_sql(
                "SELECT username, COUNT(*) FROM users WHERE username IS NOT NULL "
                "GROUP BY username HAVING COUNT(*) > 1"
            ).fetchall()
            if dupes:
                logger.error(
                    "users.username has duplicate values %s - the unique index was "
                    "NOT applied. Resolve the duplicates, then restart; until then "
                    "login resolves to an arbitrary row.", [d[0] for d in dupes],
                )
                return
            # NULL usernames (SSO-only accounts) stay distinct under a unique
            # index in both SQLite and Postgres, so they are unaffected.
            c.exec_driver_sql(
                "CREATE UNIQUE INDEX IF NOT EXISTS ux_users_username ON users(username)"
            )
    except Exception:
        # Non-fatal: the users table may not exist on a very first run, in which
        # case create_all above has just made it with the constraint inline.
        logger.debug("users.username unique backfill skipped", exc_info=True)


def init_db() -> None:
    engine = get_engine()
    Base.metadata.create_all(engine)
    _ensure_user_username_unique()
    try:
        init_timescale()
    except Exception:
        # Timescale is optional; ignore if not available
        logger.debug("timescale init skipped", exc_info=True)


def init_timescale() -> None:
    url = os.getenv("DATABASE_URL", "")
    use_ts = os.getenv("USE_TIMESCALE", "0") in ("1", "true", "True")
    if not url.startswith("postgres") or not use_ts:
        return
    engine = get_engine()
    with engine.connect() as c:
        # Enable extension
        try:
            c.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS timescaledb;")
        except Exception:
            pass
        # Convert tables to hypertables on ts column where present
        def ht(table: str, time_col: str = "ts"):
            try:
                c.exec_driver_sql(
                    f"SELECT create_hypertable('{table}', '{time_col}', if_not_exists => TRUE);"
                )
            except Exception:
                pass
        for t in (
            "sandvine_metrics",
            "zabbix_events",
            "device_health",
            "interface_stats",
            "synthetic",
            "chat_events",
            "routing_state",
            "flow_summary",
            "optical_metrics",
            "anomaly_events",
            "baseline_metrics",
        ):
            ht(t)
        # Continuous aggregates (best-effort)
        try:
            c.exec_driver_sql(
                """
                CREATE MATERIALIZED VIEW IF NOT EXISTS interface_stats_5min
                WITH (timescaledb.continuous) AS
                SELECT time_bucket('5 minutes', ts) AS bucket,
                       device_id, if_name,
                       AVG(in_bps) AS in_bps,
                       AVG(out_bps) AS out_bps,
                       AVG(util_pct) AS util_pct
                  FROM interface_stats
                 GROUP BY 1,2,3
                WITH NO DATA;
                """
            )
            c.exec_driver_sql(
                "SELECT add_continuous_aggregate_policy('interface_stats_5min', start_offset => INTERVAL '30 days', end_offset => INTERVAL '1 hour', schedule_interval => INTERVAL '5 minutes');"
            )
        except Exception:
            pass
        # Flow summaries 5-min rollup
        try:
            c.exec_driver_sql(
                """
                CREATE MATERIALIZED VIEW IF NOT EXISTS flow_summary_5min
                WITH (timescaledb.continuous) AS
                SELECT time_bucket('5 minutes', ts) AS bucket,
                       site_id, app, src_asn, dst_asn, direction,
                       SUM(bytes) AS bytes,
                       SUM(packets) AS packets
                  FROM flow_summary
                 GROUP BY 1,2,3,4,5,6
                WITH NO DATA;
                """
            )
            c.exec_driver_sql(
                "SELECT add_continuous_aggregate_policy('flow_summary_5min', start_offset => INTERVAL '30 days', end_offset => INTERVAL '1 hour', schedule_interval => INTERVAL '5 minutes');"
            )
        except Exception:
            pass
        # Sandvine latency 5-min averages (p50/p95 require toolkit; use averages here)
        try:
            c.exec_driver_sql(
                """
                CREATE MATERIALIZED VIEW IF NOT EXISTS sandvine_latency_5min
                WITH (timescaledb.continuous) AS
                SELECT time_bucket('5 minutes', ts) AS bucket,
                       device_id,
                       AVG(latency_ms) AS avg_latency_ms,
                       AVG(packet_loss) AS avg_loss
                  FROM sandvine_metrics
                 GROUP BY 1,2
                WITH NO DATA;
                """
            )
            c.exec_driver_sql(
                "SELECT add_continuous_aggregate_policy('sandvine_latency_5min', start_offset => INTERVAL '30 days', end_offset => INTERVAL '1 hour', schedule_interval => INTERVAL '5 minutes');"
            )
        except Exception:
            pass
        # Retention policies (best-effort)
        def retention(table: str, interval: str):
            try:
                c.exec_driver_sql(
                    f"SELECT add_retention_policy('{table}', INTERVAL '{interval}');"
                )
            except Exception:
                pass
        retention("interface_stats", "30 days")
        retention("device_health", "14 days")
        retention("sandvine_metrics", "30 days")
        retention("synthetic", "30 days")
        retention("flow_summary", "30 days")


# --- User helpers ---

def upsert_user(subject: str, provider: str, email: str | None, role: str) -> int:
    now = datetime.now().astimezone()
    engine = get_engine()
    with Session(engine) as s:
        from sqlalchemy import select
        q = s.execute(
            select(UserModel).where(UserModel.subject == subject, UserModel.provider == provider)
        ).scalar_one_or_none()
        if q is None:
            u = UserModel(subject=subject, provider=provider, email=email, role=role, created_at=now, last_login_at=now)
            s.add(u)
            s.flush()
            uid = u.id
        else:
            q.email = email or q.email
            q.role = role or q.role
            q.last_login_at = now
            uid = q.id
        s.commit()
        return uid


def get_user_by_identity(subject: str, provider: str) -> UserModel | None:
    engine = get_engine()
    with Session(engine) as s:
        from sqlalchemy import select
        return s.execute(
            select(UserModel).where(UserModel.subject == subject, UserModel.provider == provider)
        ).scalar_one_or_none()


def get_or_create_prefs(user_id: int) -> dict:
    engine = get_engine()
    with Session(engine) as s:
        from sqlalchemy import select
        p = s.execute(select(UserPreferenceModel).where(UserPreferenceModel.user_id == user_id)).scalar_one_or_none()
        if p is None:
            p = UserPreferenceModel(user_id=user_id, prefs={})
            s.add(p)
            s.commit()
            return {}
        return p.prefs or {}


def set_preferences(user_id: int, prefs: dict) -> dict:
    engine = get_engine()
    with Session(engine) as s:
        from sqlalchemy import select
        p = s.execute(select(UserPreferenceModel).where(UserPreferenceModel.user_id == user_id)).scalar_one_or_none()
        if p is None:
            p = UserPreferenceModel(user_id=user_id, prefs=prefs)
            s.add(p)
        else:
            # merge (shallow)
            cur = p.prefs or {}
            cur.update(prefs)
            p.prefs = cur
        s.commit()
        return p.prefs


def get_or_create_profile(user_id: int) -> dict:
    engine = get_engine()
    with Session(engine) as s:
        from sqlalchemy import select
        prof = s.execute(select(UserProfileModel).where(UserProfileModel.user_id == user_id)).scalar_one_or_none()
        if prof is None:
            prof = UserProfileModel(user_id=user_id)
            s.add(prof)
            s.commit()
        return {
            "display_name": prof.display_name,
            "timezone": prof.timezone,
            "locale": prof.locale,
        }


def update_profile(user_id: int, data: dict) -> dict:
    engine = get_engine()
    with Session(engine) as s:
        from sqlalchemy import select
        prof = s.execute(select(UserProfileModel).where(UserProfileModel.user_id == user_id)).scalar_one_or_none()
        if prof is None:
            prof = UserProfileModel(user_id=user_id)
            s.add(prof)
        prof.display_name = data.get("display_name", prof.display_name)
        prof.timezone = data.get("timezone", prof.timezone)
        prof.locale = data.get("locale", prof.locale)
        s.commit()
        return {
            "display_name": prof.display_name,
            "timezone": prof.timezone,
            "locale": prof.locale,
        }


def log_audit(user_id: int | None, action: str, target: str | None = None, meta: dict | None = None) -> None:
    engine = get_engine()
    with Session(engine) as s:
        s.add(AuditEventModel(ts=datetime.now().astimezone(), user_id=user_id, action=action, target=target, meta=meta))
        s.commit()


def log_llm(provider: str, model: str, duration_ms: float, prompt_tokens: int | None = None, completion_tokens: int | None = None, error: str | None = None) -> None:
    engine = get_engine()
    with Session(engine) as s:
        s.add(LlmLogModel(ts=datetime.now().astimezone(), provider=provider, model=model, duration_ms=duration_ms, prompt_tokens=prompt_tokens, completion_tokens=completion_tokens, error=error))
        s.commit()


def create_pending_action(user_id: int | None, tool: str, params: dict) -> int:
    engine = get_engine()
    with Session(engine) as s:
        pa = PendingActionModel(ts=datetime.now().astimezone(), user_id=user_id, tool=tool, params=params, status="pending")
        s.add(pa)
        s.commit()
        return pa.id


def approve_pending_action(action_id: int, approved: bool, result: dict | None = None) -> dict:
    engine = get_engine()
    with Session(engine) as s:
        pa = s.get(PendingActionModel, action_id)
        if not pa:
            raise ValueError("not found")
        pa.status = "approved" if approved else "denied"
        pa.result = result
        s.commit()
        return {"id": pa.id, "status": pa.status, "result": pa.result}


def execute_pending_action(action_id: int, result: dict) -> dict:
    engine = get_engine()
    with Session(engine) as s:
        pa = s.get(PendingActionModel, action_id)
        if not pa:
            raise ValueError("not found")
        if pa.status != "approved":
            raise ValueError("not approved")
        pa.status = "executed"
        pa.result = result
        s.commit()
        return {"id": pa.id, "status": pa.status, "result": pa.result}


def get_pending_action(action_id: int) -> dict | None:
    engine = get_engine()
    with Session(engine) as s:
        pa = s.get(PendingActionModel, action_id)
        if not pa:
            return None
        return {
            "id": pa.id,
            "ts": pa.ts.isoformat(),
            "user_id": pa.user_id,
            "tool": pa.tool,
            "params": pa.params,
            "status": pa.status,
            "result": pa.result,
        }


def list_pending_actions(status: str | None = None, limit: int = 100) -> list[dict]:
    engine = get_engine()
    out: list[dict] = []
    with Session(engine) as s:
        from sqlalchemy import select
        q = select(PendingActionModel).order_by(PendingActionModel.ts.desc()).limit(limit)
        if status:
            from sqlalchemy import and_
            q = select(PendingActionModel).where(PendingActionModel.status == status).order_by(PendingActionModel.ts.desc()).limit(limit)
        for pa in s.execute(q).scalars():
            out.append({
                "id": pa.id,
                "ts": pa.ts.isoformat(),
                "user_id": pa.user_id,
                "tool": pa.tool,
                "params": pa.params,
                "status": pa.status,
                "result": pa.result,
            })
    return out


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


# --- User Management Functions ---

import bcrypt


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against a bcrypt hash."""
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))


def create_user(username: str, password: str | None, email: str | None = None, 
                role: str = "user", auth_provider: str = "local", 
                display_name: str | None = None, entra_oid: str | None = None) -> UserModel:
    """Create a new user in the database."""
    engine = get_engine()
    with Session(engine) as s:
        user = UserModel(
            username=username if auth_provider == "local" else None,
            subject=username,  # Use username as subject for local users
            password_hash=hash_password(password) if password else None,
            email=email,
            role=role,
            provider=auth_provider,
            entra_oid=entra_oid,
            is_active=True,
            created_at=datetime.utcnow(),
            last_login_at=datetime.utcnow()
        )
        s.add(user)
        s.commit()
        s.refresh(user)
        return user


def get_user_by_username(username: str) -> UserModel | None:
    """Get a user by username."""
    engine = get_engine()
    with Session(engine) as s:
        return s.query(UserModel).filter(UserModel.username == username).first()


def get_user_by_email(email: str) -> UserModel | None:
    """Get a user by email."""
    engine = get_engine()
    with Session(engine) as s:
        return s.query(UserModel).filter(UserModel.email == email).first()


def get_user_by_entra_oid(oid: str) -> UserModel | None:
    """Get a user by Entra Object ID."""
    engine = get_engine()
    with Session(engine) as s:
        return s.query(UserModel).filter(UserModel.entra_oid == oid).first()


def get_user_by_id(user_id: int) -> UserModel | None:
    """Get a user by ID."""
    engine = get_engine()
    with Session(engine) as s:
        return s.query(UserModel).filter(UserModel.id == user_id).first()



def upsert_user(subject: str, provider: str, email: str | None = None, role: str | None = None) -> int:
    """Create or update a user (for SSO/Auto-provisioning). Returns user_id."""
    engine = get_engine()
    with Session(engine) as s:
        user = s.query(UserModel).filter(UserModel.subject == subject, UserModel.provider == provider).first()
        if user:
            # Update existing
            if email:
                user.email = email
            if role:
                user.role = role
            user.last_login_at = datetime.utcnow()
        else:
            # Create new
            user = UserModel(
                subject=subject,
                provider=provider,
                email=email,
                role=role or "user",
                is_active=True,
                created_at=datetime.utcnow(),
                last_login_at=datetime.utcnow()
            )
            s.add(user)
        s.commit()
        s.refresh(user)
        return user.id


def update_user_last_login(user_id: int) -> None:
    """Update user's last login timestamp."""
    engine = get_engine()
    with Session(engine) as s:
        user = s.query(UserModel).filter(UserModel.id == user_id).first()
        if user:
            user.last_login_at = datetime.utcnow()
            s.commit()


def list_users(limit: int = 100, offset: int = 0, role: str | None = None, 
               provider: str | None = None, search: str | None = None) -> List[UserModel]:
    """List users with optional filtering."""
    engine = get_engine()
    with Session(engine) as s:
        q = s.query(UserModel)
        if role:
            q = q.filter(UserModel.role == role)
        if provider:
            q = q.filter(UserModel.provider == provider)
        if search:
            q = q.filter(
                (UserModel.username.like(f"%{search}%")) | 
                (UserModel.email.like(f"%{search}%"))
            )
        return q.order_by(UserModel.created_at.desc()).limit(limit).offset(offset).all()


def update_user(user_id: int, **kwargs) -> UserModel | None:
    """Update user fields."""
    engine = get_engine()
    with Session(engine) as s:
        user = s.query(UserModel).filter(UserModel.id == user_id).first()
        if not user:
            return None
        
        # Handle password separately
        if 'password' in kwargs:
            user.password_hash = hash_password(kwargs.pop('password'))
        
        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)
        
        s.commit()
        s.refresh(user)
        return user


def delete_user(user_id: int) -> bool:
    """Delete a user."""
    engine = get_engine()
    with Session(engine) as s:
        user = s.query(UserModel).filter(UserModel.id == user_id).first()
        if not user:
            return False
        s.delete(user)
        s.commit()
        return True
