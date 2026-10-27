import logging
import os
from dotenv import load_dotenv

load_dotenv()

from typing import Optional, Dict, Any, List

from fastapi import FastAPI, HTTPException, Header, Depends
from pydantic import BaseModel

from .llm import LLMClient, LLMConfig
from .tools.network import NetworkTools
from .tools.rag import RAGTools
from .integrations.zabbix import ZabbixEvent
from .integrations.sandvine import SandvineMetric
from .correlation import correlate
from .integrations.zabbix_client import ZabbixClient
from .webhooks.zabbix import parse_payload as parse_zabbix_webhook

from .state import (
    add_zabbix_events,
    add_sandvine_metrics,
    get_recent_zabbix,
    get_recent_sandvine,
)
from .settings import load_settings, save_settings, Settings
from .integrations.sandvine_parser import parse_metrics as parse_sandvine_metrics
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.responses import Response
from fastapi import Request, Form
from fastapi import WebSocket, WebSocketDisconnect
from starlette.middleware.sessions import SessionMiddleware
from .metrics import (
    prometheus_middleware,
    metrics_endpoint,
    webhook_events_total,
    correlation_incidents_total,
    correlation_duration_seconds,
)
from .auth import login_user, logout_user, require_admin, require_auth, is_admin, check_login_backoff, record_login_failure, record_login_success
from .db import create_user, update_user, delete_user, list_users
from .agent.tools import build_registry
from .agent.tools import build_registry
from .agent.orchestrator import AgentOrchestrator
from .rag.service import RagService
import yaml


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    input: str
    metadata: Optional[Dict[str, Any]] = None


class PlanRequest(BaseModel):
    intent: str
    context: Optional[Dict[str, Any]] = None
    dry_run: bool = True


class CorrelateRequest(BaseModel):
    zabbix_events: list[ZabbixEvent]
    sandvine_metrics: list[SandvineMetric]
    site_map: Dict[str, str]
    window_sec: int = 300


class UserCreate(BaseModel):
    username: str
    password: str
    email: str
    role: str = "user"


class UserUpdate(BaseModel):
    email: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None


def create_app() -> FastAPI:
    app = FastAPI(title="Telcom AI Server", version="0.3.0")
    # Logging (configurable via settings): text/json + level
    import logging, sys, uuid, json as _json
    from datetime import datetime
    def _apply_logging(stg: Settings) -> None:
        try:
            fmt = (getattr(stg, 'log_format', None) or os.getenv("LOG_FORMAT") or "text").lower()
            level_name = (getattr(stg, 'log_level', None) or os.getenv("LOG_LEVEL") or "INFO").upper()
            level = getattr(logging, level_name, logging.INFO)
            root = logging.getLogger()
            root.handlers.clear()
            handler = logging.StreamHandler(sys.stdout)
            if fmt == "json":
                class JsonFormatter(logging.Formatter):
                    def format(self, record: logging.LogRecord) -> str:
                        data = {
                            "ts": datetime.utcnow().isoformat() + "Z",
                            "level": record.levelname,
                            "name": record.name,
                            "message": record.getMessage(),
                        }
                        return _json.dumps(data, ensure_ascii=False)
                handler.setFormatter(JsonFormatter())
            else:
                handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
            root.addHandler(handler)
            root.setLevel(level)
        except Exception:
            pass
    # Session signing secret: REQUIRED, no insecure default. A published or
    # guessable key lets anyone forge an admin session cookie, so the app refuses
    # to start rather than fall back to a literal.
    cookie_secret = (os.getenv("UI_COOKIE_SECRET") or "").strip()
    if not cookie_secret:
        raise RuntimeError(
            "UI_COOKIE_SECRET is not set - refusing to start with an unpredictable "
            "session signing key. Generate one with: "
            'python -c "import secrets; print(secrets.token_urlsafe(32))"'
        )
    # Reject placeholders in any styling (change-me, change_me, CHANGEME) and
    # short values: this is the signing key for admin sessions, so a low-entropy
    # value is as bad as a published one.
    _normalized = cookie_secret.lower().replace("-", "").replace("_", "")
    if _normalized in ("changeme", "changemeplease", "change", "secret", "password",
                       "placeholder", "replaceme", "todo", "none", "test", "dev") \
            or len(cookie_secret) < 32:
        raise RuntimeError(
            "UI_COOKIE_SECRET is a placeholder or shorter than 32 characters. "
            'Generate one with: python -c "import secrets; '
            'print(secrets.token_urlsafe(32))"'
        )
    # --- Default-deny authorization --------------------------------------------
    # Every route requires a logged-in session unless listed here. Enforced as a
    # catch-all middleware rather than per-route Depends, so a route added later
    # is protected by default: 48 of the 77 routes in this app were reachable
    # anonymously, among them GET /api/devices (returns device passwords in clear
    # text) and POST /api/devices (overwrites the device inventory).
    #
    # The machine endpoints listed here carry their own token checks; /healthz is
    # the readiness/liveness probe and /metrics is scraped by the ServiceMonitor.
    # Everything else needs a session - including /docs and /openapi.json, which
    # keep working in a browser because the browser already holds the cookie.
    PUBLIC_PATHS = frozenset({
        "/",
        "/login",
        "/logout",
        "/auth/entra/login",
        "/auth/entra/callback",
        "/healthz",
        "/metrics",
        "/favicon.ico",           # browsers ask on the login page; no route, so 404
        "/webhooks/zabbix",
        "/ingest/sandvine",
        "/ingest/flow",
    })
    PUBLIC_PREFIXES = ("/static/",)

    def _is_public(path: str) -> bool:
        return path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)

    class AuthGateMiddleware:
        """Deny unauthenticated traffic on both HTTP and WebSocket."""

        def __init__(self, app):
            self.app = app

        async def __call__(self, scope, receive, send):
            if scope["type"] in ("http", "websocket") and not _is_public(scope.get("path", "")):
                session = scope.get("session") or {}
                if not session.get("auth_user"):
                    if scope["type"] == "websocket":
                        # Refuse the handshake; uvicorn answers the client with 403.
                        await send({"type": "websocket.close",
                                    "code": 1008,
                                    "reason": "authentication required"})
                        return
                    from starlette.responses import JSONResponse, RedirectResponse
                    hdrs = {k.decode().lower(): v.decode("latin-1")
                            for k, v in scope.get("headers", [])}
                    # Pages redirect so a person lands on the login form; API calls
                    # get a 401 they can detect instead of a login page as HTML.
                    if scope.get("method") == "GET" and "text/html" in hdrs.get("accept", ""):
                        response = RedirectResponse(url="/login?error=login_required",
                                                    status_code=303)
                    else:
                        response = JSONResponse({"detail": "Authentication required"},
                                                status_code=401)
                    await response(scope, receive, send)
                    return
            await self.app(scope, receive, send)

    # Registered BEFORE SessionMiddleware on purpose: add_middleware inserts at
    # position 0, so the last one added runs outermost. SessionMiddleware has to
    # wrap this gate, otherwise scope["session"] is not populated yet and every
    # request is denied.
    app.add_middleware(AuthGateMiddleware)

    app.add_middleware(
        SessionMiddleware,
        secret_key=cookie_secret,
        # TLS terminates at the ingress, so Secure is correct by default; opt out
        # with UI_COOKIE_SECURE=0 only for plain-http access off localhost.
        https_only=os.getenv("UI_COOKIE_SECURE", "1") not in ("0", "false", "False", ""),
        same_site="lax",
        max_age=int(os.getenv("UI_SESSION_MAX_AGE", "28800")),
    )
    app.middleware("http")(prometheus_middleware)
    # Request ID + access logger middleware
    @app.middleware("http")
    async def request_id_logger(request: Request, call_next):  # type: ignore
        import logging, time
        rid = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = rid  # type: ignore
        start = time.time()
        try:
            response = await call_next(request)
        finally:
            dur = int((time.time() - start) * 1000)
            logging.getLogger("access").info(
                f"rid=%s method=%s path=%s dur_ms=%s", rid, request.method, request.url.path, dur
            )
        response.headers["x-request-id"] = rid
        return response

    def require_admin_ui(request: Request, admin_token: str = "") -> None:
        """Admin guard for the settings forms.

        An admin session is required, always. When an ADMIN_UI_TOKEN is configured
        it is verified on top of that, so the token can no longer stand in for a
        session - previously an unset token skipped the check entirely (route wide
        open) and a known token alone was enough, which mattered because the k8s
        manifest shipped the literal "change_me" as that token.
        """
        require_admin(request)
        configured = {t for t in (getattr(settings, "admin_ui_token", None),
                                  os.getenv("ADMIN_UI_TOKEN")) if t}
        if configured and admin_token not in configured:
            raise HTTPException(status_code=403, detail="Admin token mismatch")

    # WS action broadcast set
    app.state.action_sockets = set()

    # Mount static files for JavaScript utilities
    from fastapi.staticfiles import StaticFiles
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    if os.path.exists(static_dir):
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    # LLM configuration: prefer UI settings where present, fallback to env
    def build_llm_config_from_settings(stg: Settings) -> LLMConfig:
        return LLMConfig(
            provider=(stg.llm_provider or os.getenv("LLM_PROVIDER") or "mock"),
            base_url=(stg.llm_base_url or os.getenv("LLM_BASE_URL") or "http://vllm:8000"),
            model=(stg.llm_model or os.getenv("LLM_MODEL") or "meta-llama/Llama-3.1-8B-Instruct"),
            api_key=os.getenv("LLM_API_KEY"),
            max_tokens=(stg.llm_max_tokens or int(os.getenv("LLM_MAX_TOKENS", "512"))),
            temperature=(stg.llm_temperature or float(os.getenv("LLM_TEMPERATURE", "0.2"))),
        )

    def effective_config(stg: Settings) -> Dict[str, Any]:
        llm_eff = build_llm_config_from_settings(stg)
        fmt = (getattr(stg, 'log_format', None) or os.getenv("LOG_FORMAT") or "text").lower()
        lvl = (getattr(stg, 'log_level', None) or os.getenv("LOG_LEVEL") or "INFO").upper()
        return {
            "llm": {
                "provider": llm_eff.provider,
                "base_url": llm_eff.base_url,
                "model": llm_eff.model,
                "max_tokens": llm_eff.max_tokens,
                "temperature": llm_eff.temperature,
                "has_api_key": bool(os.getenv("LLM_API_KEY")),
            },
            "logging": {
                "format": fmt,
                "level": lvl,
            },
            "speech": {
                "stt_base_url": (getattr(stg, 'stt_base_url', None) or os.getenv('STT_BASE_URL') or None),
                "tts_base_url": (getattr(stg, 'tts_base_url', None) or os.getenv('TTS_BASE_URL') or None),
            },
        }

    settings = load_settings()
    llm_cfg = build_llm_config_from_settings(settings)
    llm = LLMClient(llm_cfg)
    net_tools = NetworkTools(settings)
    rag_tools = RAGTools()
    _apply_logging(settings)

    # Initialize database (SQLite by default)
    try:
        from .db import init_db, save_zabbix_events as db_save_zbx, save_sandvine_metrics as db_save_sand, recent_zabbix as db_recent_zbx, recent_sandvine as db_recent_sand
        init_db()
        db_ok = True
    except Exception:
        db_ok = False

    # Seed an admin password only if no local account has one. This is a
    # first-run bootstrap, not a login fallback: it never overrides a password.
    if db_ok:
        try:
            from .auth import bootstrap_admin_password
            bootstrap_admin_password()
        except Exception:
            import logging as _logging
            _logging.getLogger(__name__).exception("admin bootstrap failed")

    @app.get("/healthz")
    def healthz() -> Dict[str, str]:
        return {"status": "ok"}

    @app.get("/", response_class=RedirectResponse)
    async def overview_root(request: Request) -> RedirectResponse:
        return RedirectResponse(url="/login", status_code=302)

    @app.get("/overview", response_class=HTMLResponse)
    async def overview_page(request: Request) -> HTMLResponse:
        # Require authentication - redirect to login if not logged in
        if not request.session.get("auth_user"):
            return RedirectResponse(url="/login", status_code=302)
        
        from fastapi.templating import Jinja2Templates
        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        return templates.TemplateResponse("overview.html", {"request": request, "is_admin": is_admin(request)})

    @app.get("/health/summary")
    async def health_summary() -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        # DB
        try:
            from .db import get_engine
            with get_engine().connect() as c:
                c.exec_driver_sql("SELECT 1")
            out["db"] = {"ok": True}
        except Exception as e:
            out["db"] = {"ok": False, "error": str(e)}
        # STT
        stt_url = getattr(settings, 'stt_base_url', None) or os.getenv("STT_BASE_URL")
        if stt_url:
            try:
                import httpx
                async with httpx.AsyncClient(timeout=3.0) as client:
                    r = await client.get(stt_url.rstrip("/") + "/health")
                    out["stt"] = {"ok": r.status_code == 200}
            except Exception as e:
                out["stt"] = {"ok": False, "error": str(e)}
        else:
            out["stt"] = {"ok": False, "configured": False}
        # TTS
        tts_url = getattr(settings, 'tts_base_url', None) or os.getenv("TTS_BASE_URL")
        if tts_url:
            try:
                import httpx
                async with httpx.AsyncClient(timeout=3.0) as client:
                    r = await client.get(tts_url.rstrip("/") + "/health")
                    out["tts"] = {"ok": r.status_code == 200}
            except Exception as e:
                out["tts"] = {"ok": False, "error": str(e)}
        else:
            out["tts"] = {"ok": False, "configured": False}
        # Flow collector activity: recent rows
        try:
            from sqlalchemy import text
            from .db import get_engine
            is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
            q = text("SELECT COUNT(*) FROM flow_summary WHERE ts >= {}".format(
                "datetime('now','-10 minutes')" if is_sqlite else "now() - interval '10 minutes'"
            ))
            with get_engine().connect() as c:
                cnt = int(c.execute(q).scalar() or 0)
            out["flow"] = {"ok": cnt > 0, "recent": cnt}
        except Exception as e:
            out["flow"] = {"ok": False, "error": str(e)}
        # LLM recent summary
        try:
            from sqlalchemy import text
            from .db import get_engine
            is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
            q = text("SELECT COUNT(*), AVG(duration_ms) FROM llm_logs WHERE ts >= {}".format(
                "datetime('now','-60 minutes')" if is_sqlite else "now() - interval '60 minutes'"
            ))
            with get_engine().connect() as c:
                row = c.execute(q).fetchone()
            out["llm"] = {"count": int(row[0] or 0), "avg_ms": float(row[1] or 0.0)}
        except Exception:
            pass
        return out

    # Background pollers (optional)
    @app.on_event("startup")
    async def maybe_start_pollers():
        import asyncio
        if os.getenv("ENABLE_POLLERS", "0") not in ("1", "true", "True"):
            return
        cfg = os.getenv("DEVICE_CONFIG", os.path.join(os.getcwd(), "data", "devices.yaml"))
        interval = int(os.getenv("POLL_INTERVAL_SEC", "60"))

        async def loop():
            from .collectors.poller import run_once
            while True:
                try:
                    await asyncio.to_thread(run_once, cfg)
                except Exception:
                    pass
                await asyncio.sleep(max(10, interval))

        asyncio.create_task(loop())

        # Synthetic pings (optional)
        if os.getenv("ENABLE_SYNTHETIC", "0") in ("1", "true", "True"):
            syn_cfg = os.getenv("SYNTHETIC_CONFIG", os.path.join(os.getcwd(), "data", "synthetic.yaml"))

            async def syn_loop():
                from .collectors.synthetic import run_loop as syn_run
                await asyncio.to_thread(syn_run, syn_cfg, 30)

            asyncio.create_task(syn_loop())

    # Proactive Monitoring startup
    @app.on_event("startup")
    async def startup_monitoring():
        from .monitoring.startup import start_snmp_monitoring, start_anomaly_detection, start_prediction_engine
        await start_snmp_monitoring(app)
        await start_anomaly_detection(app)
        await start_prediction_engine(app)

    @app.on_event("shutdown")
    async def stop_monitoring():
        """Clean up monitoring tasks on shutdown."""
        from .monitoring.startup import stop_monitoring_tasks
        await stop_monitoring_tasks(app)

    # --- ASN registry seed (optional) ---
    @app.on_event("startup")
    async def maybe_seed_asn_registry():
        cfg = os.getenv("ASN_CONFIG", os.path.join(os.getcwd(), "data", "asn.yaml"))
        if not os.path.isfile(cfg):
            return
        try:
            with open(cfg, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            entries = data.get("asn", {})
            if not isinstance(entries, dict):
                return
            from sqlalchemy.orm import Session
            from .db import get_engine, AsnRegistryModel
            with Session(get_engine()) as s:
                for k, v in entries.items():
                    try:
                        asn = int(k)
                    except Exception:
                        continue
                    name = str(v)
                    obj = s.get(AsnRegistryModel, asn)
                    if obj:
                        obj.name = name
                    else:
                        s.add(AsnRegistryModel(asn=asn, name=name))
                s.commit()
        except Exception:
            pass

    # --- App categories + ASN prefix DB (optional) ---
    @app.on_event("startup")
    async def load_taxonomies():
        from .utils.app_categorizer import load_apps_config
        from .utils.asn_resolver import load_prefix_db
        apps_cfg = os.getenv("APPS_CONFIG", os.path.join(os.getcwd(), "data", "apps.yaml"))
        asn_pref = os.getenv("ASN_PREFIXES", os.path.join(os.getcwd(), "data", "asn_prefixes.csv"))
        load_apps_config(apps_cfg)
        load_prefix_db(asn_pref)

    def _asn_label(asn: int | None) -> str:
        if asn is None:
            return "unknown"
        try:
            from sqlalchemy.orm import Session
            from .db import get_engine, AsnRegistryModel
            with Session(get_engine()) as s:
                obj = s.get(AsnRegistryModel, int(asn))
                if obj and obj.name:
                    return f"AS{asn} {obj.name}"
        except Exception:
            pass
        return f"AS{asn}"

    @app.get("/metrics")
    async def metrics():
        return await metrics_endpoint()

    # RAG Service
    rag_service = RagService()

    # Agent orchestrator + tools
    registry = build_registry({
        "net_tools": net_tools,
        "db": {"engine": lambda: __import__(__name__.rsplit(".",1)[0] + ".db", fromlist=["get_engine"]).db.get_engine(), "is_sqlite": lambda: (os.getenv("DATABASE_URL", "sqlite").startswith("sqlite"))},
    })
    agent = AgentOrchestrator(llm_client=llm, tools_registry=registry, rag_service=rag_service)

    @app.post("/chat")
    async def chat(req: ChatRequest) -> Dict[str, Any]:
        try:
            out = await agent.chat(req.input, meta={"site": (req.metadata or {}).get("site") if req.metadata else None})
            return out
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {"reply": f"Error: {str(e)}", "error": str(e)}

    @app.post("/actions/plan")
    async def plan(request: Request, req: PlanRequest) -> Dict[str, Any]:
        plan = net_tools.propose_change_plan(
            target=req.intent, context=req.context or {}, dry_run=req.dry_run
        )
        # This handler had no `request` parameter, so the two blocks below raised
        # NameError on every call and the blanket except hid it - a remediation
        # plan was never recorded in the audit log. Both the identity lookup and
        # the write were commented-out-in-spirit code that had never run.
        uid = _current_user_id(request)
        if uid:
            try:
                import logging
                from .db import log_audit
                log_audit(uid, "plan_requested", target=req.intent,
                          meta={"dry_run": req.dry_run})
            except Exception:
                logging.getLogger(__name__).warning(
                    "could not write plan_requested audit entry", exc_info=True)
        else:
            import logging
            logging.getLogger(__name__).warning(
                "plan requested without a resolvable user session; not audited")
        return {"plan": plan}

    @app.post("/correlate")
    async def correlate_endpoint(req: CorrelateRequest) -> Dict[str, Any]:
        import time
        t0 = time.time()
        incidents = correlate(
            req.zabbix_events, req.sandvine_metrics, req.site_map, req.window_sec
        )
        correlation_duration_seconds.observe(time.time() - t0)
        # Convert dataclasses to dicts
        out = []
        for inc in incidents:
            out.append(
                {
                    "site_id": inc.site_id,
                    "window_start": inc.window_start.isoformat(),
                    "window_end": inc.window_end.isoformat(),
                    "devices": inc.devices,
                    "status_summary": inc.status_summary,
                    "metrics_summary": inc.metrics_summary,
                    "evidence": inc.evidence,
                    "confidence": inc.confidence,
                }
            )
        correlation_incidents_total.inc(len(out))
        return {"incidents": out}

    @app.post("/webhooks/zabbix")
    async def zabbix_webhook(payload: Dict[str, Any], x_zabbix_token: str | None = Header(default=None)) -> Dict[str, Any]:
        secret = settings.zabbix_token or os.getenv("ZABBIX_WEBHOOK_TOKEN")
        if not secret:
            raise HTTPException(status_code=500, detail="Webhook token not configured")
        if x_zabbix_token != secret:
            raise HTTPException(status_code=401, detail="Unauthorized")
        events = parse_zabbix_webhook(payload, mapping=settings.zabbix_mapping)
        if db_ok:
            count = db_save_zbx([e.model_dump() for e in events])
        else:
            count = add_zabbix_events(events)
        webhook_events_total.labels(source="zabbix").inc(count)
        return {"accepted": count}

    @app.post("/ingest/sandvine")
    async def sandvine_ingest(metrics: Any, x_token: str | None = Header(default=None)) -> Dict[str, Any]:
        secret = settings.sandvine_token or os.getenv("SANDVINE_INGEST_TOKEN")
        if not secret:
            # Was fail-open: with no token configured anyone could post telemetry
            # that the correlation and remediation paths act on.
            raise HTTPException(status_code=500, detail="Ingest token not configured")
        if x_token != secret:
            raise HTTPException(status_code=401, detail="Unauthorized")
        # Accept either typed metrics or raw array and map with settings
        parsed: list[SandvineMetric] = []
        if isinstance(metrics, list):
            try:
                # If already valid schema
                parsed = [SandvineMetric(**m) if isinstance(m, dict) else m for m in metrics]  # type: ignore
            except Exception:
                parsed = parse_sandvine_metrics(metrics, mapping=settings.sandvine_mapping)
        else:
            raise HTTPException(status_code=400, detail="Invalid payload")
        if db_ok:
            count = db_save_sand([m.model_dump() for m in parsed])
        else:
            count = add_sandvine_metrics(parsed)
        webhook_events_total.labels(source="sandvine").inc(count)
        return {"accepted": count}

    @app.get("/events/zabbix")
    async def recent_zabbix(limit: int = 100) -> Dict[str, Any]:
        if db_ok:
            return {"events": db_recent_zbx(limit)}
        events = get_recent_zabbix(limit)
        return {"events": [e.model_dump() for e in events]}

    @app.get("/metrics/sandvine")
    async def recent_sandvine(limit: int = 100) -> Dict[str, Any]:
        if db_ok:
            return {"metrics": db_recent_sand(limit)}
        metrics = get_recent_sandvine(limit)
        return {"metrics": [m.model_dump() for m in metrics]}

    # --- Proactive Monitoring & Active Insights ---

    @app.get("/dashboard/insights", response_class=HTMLResponse)
    async def insights_dashboard(request: Request) -> HTMLResponse:
        """Active Insights dashboard page."""
        from fastapi.templating import Jinja2Templates
        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        return templates.TemplateResponse("insights_dashboard.html", {
            "request": request,
            "is_admin": is_admin(request)
        })

    @app.get("/api/monitoring/active-insights")
    async def get_active_insights() -> Dict[str, Any]:
        """Get all active anomalies and statistics."""
        try:
            from .monitoring.anomaly_detector import AnomalyDetector
            detector = AnomalyDetector()
            
            anomalies = detector.get_active_anomalies(limit=50)
            
            # Calculate stats
            critical_count = sum(1 for a in anomalies if a["severity"] == "critical")
            warning_count = sum(1 for a in anomalies if a["severity"] == "warning")
            info_count = sum(1 for a in anomalies if a["severity"] == "info")
            
            # Get resolved count for today
            from datetime import datetime, timedelta
            from sqlalchemy import select, and_
            from .db import get_engine, AnomalyEventModel
            from sqlalchemy.orm import Session
            
            today_start = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
            with Session(get_engine()) as session:
                resolved_query = select(AnomalyEventModel).where(
                    and_(
                        AnomalyEventModel.resolved_at >= today_start,
                        AnomalyEventModel.resolved_at.isnot(None)
                    )
                )
                resolved_today = len(list(session.execute(resolved_query).scalars()))
            
            return {
                "anomalies": anomalies,
                "stats": {
                    "critical": critical_count,
                    "warning": warning_count,
                    "info": info_count,
                    "resolved_today": resolved_today,
                }
            }
        except Exception as e:
            logger = __import__("logging").getLogger(__name__)
            logger.error(f"Failed to get active insights: {e}")
            return {
                "anomalies": [],
                "stats": {
                    "critical": 0,
                    "warning": 0,
                    "info": 0,
                    "resolved_today": 0,
                }
            }

    @app.post("/api/monitoring/anomaly/{anomaly_id}/resolve")
    async def resolve_anomaly(anomaly_id: int) -> Dict[str, str]:
        """Mark an anomaly as resolved."""
        try:
            from .monitoring.anomaly_detector import AnomalyDetector
            detector = AnomalyDetector()
            detector.mark_anomaly_resolved(anomaly_id)
            return {"status": "ok", "message": "Anomaly resolved"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/monitoring/anomaly/{anomaly_id}/analyze")
    async def analyze_anomaly_endpoint(anomaly_id: int) -> Dict[str, Any]:
        """Trigger LLM analysis for a specific anomaly."""
        try:
            from .monitoring.root_cause import RootCauseAnalyzer
            analyzer = RootCauseAnalyzer(llm)
            analysis = await analyzer.analyze_anomaly(anomaly_id)
            return {"status": "ok", "analysis": analysis}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/api/monitoring/anomaly/{anomaly_id}/feedback")
    async def anomaly_feedback(anomaly_id: int, feedback: str) -> Dict[str, str]:
        """Provide operator feedback on anomaly detection accuracy."""
        try:
            from .monitoring.anomaly_detector import AnomalyDetector
            detector = AnomalyDetector()
            detector.provide_feedback(anomaly_id, feedback)
            return {"status": "ok", "message": "Feedback recorded"}
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))


    # --- Auth + UI ---

    # --- Admin User Management ---
    @app.get("/admin/users", response_class=HTMLResponse)
    async def admin_users_page(request: Request, q: str = "", role: str = "", provider: str = "", page: int = 1, page_size: int = 25) -> HTMLResponse:
        require_admin(request)
        from fastapi.templating import Jinja2Templates
        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        
        offset = (page - 1) * page_size
        users = list_users(limit=page_size, offset=offset, role=role or None, provider=provider or None, search=q or None)
        
        # Simple pagination check
        has_next = len(users) == page_size
        has_prev = page > 1
        
        return templates.TemplateResponse("admin_users.html", {
            "request": request, 
            "rows": users, 
            "q": q, 
            "role": role, 
            "provider": provider, 
            "page": page, 
            "page_size": page_size,
            "has_next": has_next, 
            "has_prev": has_prev,
            "is_admin": True
        })

    @app.post("/admin/users/create")
    async def admin_create_user(request: Request, username: str = Form(...), password: str = Form(...), email: str = Form(...), role: str = Form(...)) -> RedirectResponse:
        require_admin(request)
        try:
            create_user(username=username, password=password, email=email, role=role, auth_provider="local")
        except Exception:
            pass # Handle duplicate or error
        return RedirectResponse(url="/admin/users", status_code=303)

    @app.post("/admin/users/{user_id}/update")
    async def admin_update_user(request: Request, user_id: int, email: str = Form(...), role: str = Form(...), password: str = Form(None)) -> RedirectResponse:
        require_admin(request)
        update_user(user_id, email=email, role=role, password=password if password else None)
        return RedirectResponse(url="/admin/users", status_code=303)

    @app.post("/admin/users/{user_id}/delete")
    async def admin_delete_user(request: Request, user_id: int) -> RedirectResponse:
        require_admin(request)
        delete_user(user_id)
        return RedirectResponse(url="/admin/users", status_code=303)
    
    @app.post("/admin/users/role")
    async def admin_change_role(request: Request, user_id: int = Form(...), role: str = Form(...)) -> RedirectResponse:
        require_admin(request)
        if role not in ("admin", "user"):
            raise HTTPException(status_code=400, detail="Invalid role")
        update_user(user_id, role=role)
        # Role changes were not audited at all here. The version that did audit
        # lives further down the file at the same path, so FastAPI never reaches
        # it - the first matching route wins.
        try:
            from .db import log_audit
            log_audit(_current_user_id(request), "role_change",
                      target=str(user_id), meta={"role": role})
        except Exception:
            logging.getLogger(__name__).warning(
                "audit write failed for role_change", exc_info=True)
        return RedirectResponse(url="/admin/users", status_code=303)

    # --- RAG / Knowledge Base ---

    @app.get("/admin/knowledge-base", response_class=HTMLResponse)
    async def admin_knowledge_base_page(request: Request) -> HTMLResponse:
        require_admin(request)
        from fastapi.templating import Jinja2Templates
        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        documents = rag_service.list_documents()
        return templates.TemplateResponse("admin_knowledge_base.html", {
            "request": request,
            "is_admin": is_admin(request),
            "documents": documents
        })

    @app.post("/api/rag/ingest/url")
    async def rag_ingest_url(request: Request, url: str = Form(...)) -> RedirectResponse:
        require_admin(request)
        try:
            rag_service.ingest_url(url)
            return RedirectResponse(url="/admin/knowledge-base?success=Ingested URL", status_code=303)
        except Exception as e:
            return RedirectResponse(url=f"/admin/knowledge-base?error={str(e)}", status_code=303)

    @app.post("/api/rag/ingest/file")
    async def rag_ingest_file(request: Request, file: Any = None) -> RedirectResponse:
        from fastapi import UploadFile, File as FastAPIFile
        require_admin(request)
        try:
            # Get file from form
            form = await request.form()
            uploaded_file = form.get("file")
            if not uploaded_file:
                return RedirectResponse(url="/admin/knowledge-base?error=No file uploaded", status_code=303)
            
            filename = uploaded_file.filename
            content = await uploaded_file.read()
            
            if not content:
                return RedirectResponse(url="/admin/knowledge-base?error=Empty file", status_code=303)
            
            result = rag_service.ingest_file(content, filename)
            if result.get("status") == "success":
                chunks = result.get("chunks_added", 0)
                return RedirectResponse(url=f"/admin/knowledge-base?success=Ingested {filename} ({chunks} chunks)", status_code=303)
            else:
                return RedirectResponse(url=f"/admin/knowledge-base?error={result.get('reason', 'Failed to ingest')}", status_code=303)
        except Exception as e:
            import traceback
            traceback.print_exc()
            return RedirectResponse(url=f"/admin/knowledge-base?error={str(e)}", status_code=303)

    @app.post("/api/rag/search")
    async def rag_search(request: Request, q: str = Form(...)) -> Dict[str, Any]:
        require_admin(request)
        return rag_service.search(q)
    
    @app.post("/api/rag/documents/delete")
    async def rag_delete_document(request: Request, doc_id: str = Form(...)) -> RedirectResponse:
        require_admin(request)
        rag_service.delete_document(doc_id)
        return RedirectResponse(url="/admin/knowledge-base", status_code=303)

    # --- Entra ID (OIDC) ---
    def _oauth():
        from authlib.integrations.starlette_client import OAuth
        tenant = os.getenv("ENTRA_TENANT_ID")
        client_id = os.getenv("ENTRA_CLIENT_ID")
        client_secret = os.getenv("ENTRA_CLIENT_SECRET")
        if not tenant or not client_id or not client_secret:
            return None
        oauth = OAuth()
        discovery = f"https://login.microsoftonline.com/{tenant}/v2.0/.well-known/openid-configuration"
        oauth.register(
            name="entra",
            server_metadata_url=discovery,
            client_id=client_id,
            client_secret=client_secret,
            client_kwargs={"scope": "openid email profile"},
        )
        return oauth

    @app.get("/auth/entra/login")
    async def entra_login(request: Request):
        oauth = _oauth()
        if not oauth:
            raise HTTPException(status_code=400, detail="Entra ID not configured")
        redirect_uri = os.getenv("ENTRA_REDIRECT_URI", request.url_for("entra_callback"))
        return await oauth.entra.authorize_redirect(request, redirect_uri)

    @app.get("/auth/entra/callback")
    async def entra_callback(request: Request):
        oauth = _oauth()
        if not oauth:
            raise HTTPException(status_code=400, detail="Entra ID not configured")
        token = await oauth.entra.authorize_access_token(request)
        claims = token.get("userinfo") or token.get("id_token_claims") or {}
        email = claims.get("email") or claims.get("preferred_username") or claims.get("upn") or claims.get("name")
        request.session["auth_user"] = email or "entra-user"
        request.session["auth_sub"] = claims.get("sub") or email or "entra-user"
        # Determine role by groups first (if present), else fallback to emails
        grp_claim = claims.get("groups") or []
        try:
            groups = [g.strip() for g in (grp_claim if isinstance(grp_claim, list) else [grp_claim]) if g]
        except Exception:
            groups = []
        admin_g = [g.strip() for g in os.getenv("ENTRA_ADMIN_GROUP_IDS", "").split(",") if g.strip()]
        user_g = [g.strip() for g in os.getenv("ENTRA_USER_GROUP_IDS", "").split(",") if g.strip()]
        role = None
        if groups and admin_g and any(g in admin_g for g in groups):
            role = "admin"
        elif groups and user_g and any(g in user_g for g in groups):
            role = "user"
        if role is None:
            admins = [e.strip().lower() for e in (os.getenv("ENTRA_ADMIN_EMAILS", "").split(",") if os.getenv("ENTRA_ADMIN_EMAILS") else [])]
            role = "admin" if email and email.lower() in admins else "user"
        request.session["auth_role"] = role
        request.session["auth_provider"] = "entra"
        # Upsert user in DB and log audit
        try:
            from .db import upsert_user, log_audit
            uid = upsert_user(subject=request.session.get("auth_sub"), provider="entra", email=email, role=role)
            log_audit(uid, "login", target="entra")
        except Exception:
            pass
            return RedirectResponse(url="/overview", status_code=303)

    @app.get("/login", response_class=HTMLResponse)
    async def login_page(request: Request) -> HTMLResponse:
        from fastapi.templating import Jinja2Templates

        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        return templates.TemplateResponse("login.html", {"request": request, "error": request.query_params.get("error"), "entra_enabled": bool(os.getenv("ENTRA_TENANT_ID") and os.getenv("ENTRA_CLIENT_ID") and os.getenv("ENTRA_CLIENT_SECRET")), "is_admin": is_admin(request)})

    @app.post("/login")
    async def login(request: Request, username: str = Form(""), password: str = Form("")) -> RedirectResponse:
        try:
            # Rate limit/backoff check
            check_login_backoff(request, username)
            login_user(request, username, password)
            request.session["auth_provider"] = "local"
            request.session["auth_sub"] = username
            # Upsert user row and log audit
            try:
                from .db import upsert_user, log_audit
                role = request.session.get("auth_role", "user")
                uid = upsert_user(subject=username, provider="local", email=username, role=role)
                log_audit(uid, "login", target="local")
            except Exception:
                pass
            # success resets counters
            record_login_success(request, username)
            return RedirectResponse(url="/overview", status_code=303)
        except HTTPException:
            # failed auth; record attempt
            try:
                record_login_failure(request, username)
            except Exception:
                pass
            return RedirectResponse(url="/login?error=1", status_code=303)

    @app.get("/logout")
    async def logout(request: Request) -> RedirectResponse:
        try:
            from .db import get_user_by_identity, log_audit
            sub = request.session.get("auth_sub")
            prov = request.session.get("auth_provider")
            if sub and prov:
                u = get_user_by_identity(sub, prov)
                if u:
                    log_audit(u.id, "logout")
        except Exception:
            pass
        logout_user(request)
        return RedirectResponse(url="/login", status_code=303)

    @app.get("/console", response_class=HTMLResponse)
    async def console(request: Request) -> HTMLResponse:
        # Require authentication - redirect to login if not logged in
        if not request.session.get("auth_user"):
            return RedirectResponse(url="/login", status_code=302)
        
        from fastapi.templating import Jinja2Templates

        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        return templates.TemplateResponse(
            "console.html",
            {
                "request": request,
                "is_admin": is_admin(request),
                "auth_user": request.session.get("auth_user"),
                "auth_role": request.session.get("auth_role"),
                "auth_provider": request.session.get("auth_provider", "local"),
            },
        )

    # --- Me (profile + preferences + audit) ---
    def _current_user_id(req: Request) -> int | None:
        """Resolve the signed-in user, or None.

        Took no arguments before and closed over a "request" name that does not
        exist in this scope, so the body raised NameError on every call, the
        blanket except swallowed it, and /me/* answered 401 for a perfectly valid
        session. The request is now passed in and real errors are allowed to
        surface instead of masquerading as "not authenticated".
        """
        from .db import get_user_by_id, get_user_by_identity
        uid = req.session.get("user_id")
        if uid:
            user = get_user_by_id(int(uid))
            return user.id if user else None
        sub = req.session.get("auth_sub")
        prov = req.session.get("auth_provider")
        if not sub or not prov:
            return None
        user = get_user_by_identity(subject=sub, provider=prov)
        return user.id if user else None

    @app.get("/me/preferences")
    async def me_preferences(request: Request) -> Dict[str, Any]:
        from .db import get_or_create_prefs
        uid = _current_user_id(request)
        if not uid:
            raise HTTPException(status_code=401, detail="Not authenticated")
        return {"prefs": get_or_create_prefs(uid)}

    @app.put("/me/preferences")
    async def me_preferences_put(request: Request, prefs: Dict[str, Any]) -> Dict[str, Any]:
        from .db import set_preferences, log_audit
        uid = _current_user_id(request)
        if not uid:
            raise HTTPException(status_code=401, detail="Not authenticated")
        out = set_preferences(uid, prefs)
        try:
            log_audit(uid, "prefs_update", target="/me/preferences", meta=prefs)
        except Exception:
            logging.getLogger(__name__).warning(
                "audit write failed for prefs_update", exc_info=True)
        return {"prefs": out}

    @app.get("/me/profile")
    async def me_profile(request: Request) -> Dict[str, Any]:
        from .db import get_or_create_profile, get_user_by_identity
        uid = _current_user_id(request)
        if not uid:
            raise HTTPException(status_code=401, detail="Not authenticated")
        prof = get_or_create_profile(uid)
        return {"profile": prof}

    @app.put("/me/profile")
    async def me_profile_put(request: Request, profile: Dict[str, Any]) -> Dict[str, Any]:
        from .db import update_profile, log_audit
        uid = _current_user_id(request)
        if not uid:
            raise HTTPException(status_code=401, detail="Not authenticated")
        out = update_profile(uid, profile)
        try:
            log_audit(uid, "profile_update", target="/me/profile", meta=profile)
        except Exception:
            logging.getLogger(__name__).warning(
                "audit write failed for profile_update", exc_info=True)
        return {"profile": out}

    @app.get("/me/audit")
    async def me_audit(request: Request, limit: int = 50) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import get_engine
        uid = _current_user_id(request)
        if not uid:
            raise HTTPException(status_code=401, detail="Not authenticated")
        q = text(
            "SELECT ts, action, target FROM audit_events WHERE user_id = :uid ORDER BY ts DESC LIMIT :lim"
        )
        with get_engine().connect() as c:
            rows = c.execute(q, {"uid": uid, "lim": limit}).fetchall()
        return {"events": [{"ts": str(r[0]), "action": r[1], "target": r[2]} for r in rows]}

    # --- Admin views (users, audit) ---
    @app.get("/admin/users", response_class=HTMLResponse)
    async def admin_users(request: Request, q: str | None = None, role: str | None = None, provider: str | None = None, page: int = 1, page_size: int = 50) -> HTMLResponse:
        if not is_admin(request):
            raise HTTPException(status_code=403, detail="Admin required")
        from sqlalchemy import text
        from fastapi.templating import Jinja2Templates
        page = max(1, int(page))
        page_size = max(10, min(int(page_size), 200))
        off = (page - 1) * page_size
        where = ["1=1"]
        params: Dict[str, Any] = {}
        if q:
            where.append("(email ILIKE :q OR subject ILIKE :q)")
            params["q"] = f"%{q}%"
        if role:
            where.append("role = :role")
            params["role"] = role
        if provider:
            where.append("provider = :provider")
            params["provider"] = provider
        count_sql = text("SELECT COUNT(*) FROM users WHERE " + " AND ".join(where))
        sql = text(
            "SELECT id, email, subject, provider, role, last_login_at FROM users WHERE "
            + " AND ".join(where)
            + " ORDER BY (last_login_at IS NULL), last_login_at DESC, id DESC LIMIT :lim OFFSET :off"
        )
        params_pag = {**params, "lim": page_size, "off": off}
        from .db import get_engine
        with get_engine().connect() as c:
            total = int(c.execute(count_sql, params).scalar() or 0)
            rows = c.execute(sql, params_pag).fetchall()
        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        has_prev = page > 1
        has_next = off + len(rows) < total
        return templates.TemplateResponse("admin_users.html", {"request": request, "is_admin": True, "rows": rows, "q": q or "", "role": role or "", "provider": provider or "", "page": page, "page_size": page_size, "has_prev": has_prev, "has_next": has_next, "total": total})

    @app.post("/admin/users/role")
    async def admin_users_role(request: Request, user_id: int = Form(...), role: str = Form(...)) -> RedirectResponse:
        if not is_admin(request):
            raise HTTPException(status_code=403, detail="Admin required")
        from sqlalchemy import text
        from .db import get_engine, log_audit
        if role not in ("admin", "user"):
            raise HTTPException(status_code=400, detail="Invalid role")
        with get_engine().connect() as c:
            c.execute(text("UPDATE users SET role = :r WHERE id = :id"), {"r": role, "id": user_id})
            c.commit()
        try:
            sub = request.session.get("auth_sub")
            prov = request.session.get("auth_provider")
            from .db import get_user_by_identity
            u = get_user_by_identity(sub, prov) if sub and prov else None
            log_audit(u.id if u else None, "role_change", target=str(user_id), meta={"role": role})
        except Exception:
            pass
        return RedirectResponse(url="/admin/users", status_code=303)

    @app.get("/admin/users.csv")
    async def admin_users_csv(request: Request, q: str | None = None, role: str | None = None, provider: str | None = None, page: int = 1, page_size: int = 200, all: int = 0) -> Response:
        if not is_admin(request):
            raise HTTPException(status_code=403, detail="Admin required")
        from sqlalchemy import text
        page = max(1, int(page))
        page_size = max(10, min(int(page_size), 10000))
        off = (page - 1) * page_size
        where = ["1=1"]
        params: Dict[str, Any] = {"lim": page_size, "off": off}
        if q:
            where.append("(email ILIKE :q OR subject ILIKE :q)")
            params["q"] = f"%{q}%"
        if role:
            where.append("role = :role")
            params["role"] = role
        if provider:
            where.append("provider = :provider")
            params["provider"] = provider
        if all:
            sql = text(
                "SELECT id, email, subject, provider, role, last_login_at FROM users WHERE "
                + " AND ".join(where)
                + " ORDER BY (last_login_at IS NULL), last_login_at DESC, id DESC"
            )
        else:
            sql = text(
                "SELECT id, email, subject, provider, role, last_login_at FROM users WHERE "
                + " AND ".join(where)
                + " ORDER BY (last_login_at IS NULL), last_login_at DESC, id DESC LIMIT :lim OFFSET :off"
            )
        from .db import get_engine
        import csv, io
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["id","email","subject","provider","role","last_login_at"])
        with get_engine().connect() as c:
            for r in c.execute(sql, params):
                writer.writerow([r[0], r[1] or "", r[2], r[3], r[4], r[5]])
        return Response(content=buf.getvalue(), media_type="text/csv")

    @app.get("/admin/audit.csv")
    async def admin_audit_csv(request: Request, q: str | None = None, action: str | None = None, page: int = 1, page_size: int = 1000, all: int = 0) -> Response:
        if not is_admin(request):
            raise HTTPException(status_code=403, detail="Admin required")
        from sqlalchemy import text
        page = max(1, int(page))
        page_size = max(50, min(int(page_size), 10000))
        off = (page - 1) * page_size
        where = ["1=1"]
        params: Dict[str, Any] = {"lim": page_size, "off": off}
        if action:
            where.append("action = :action")
            params["action"] = action
        if q:
            where.append("user_id IN (SELECT id FROM users WHERE email ILIKE :q OR subject ILIKE :q)")
            params["q"] = f"%{q}%"
        if all:
            sql = text("SELECT ts, user_id, action, target FROM audit_events WHERE " + " AND ".join(where) + " ORDER BY ts DESC")
        else:
            sql = text("SELECT ts, user_id, action, target FROM audit_events WHERE " + " AND ".join(where) + " ORDER BY ts DESC LIMIT :lim OFFSET :off")
        from .db import get_engine
        import csv, io
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["ts","user_id","action","target"])
        with get_engine().connect() as c:
            for r in c.execute(sql, params):
                writer.writerow([r[0], r[1], r[2], r[3] or ""])
        return Response(content=buf.getvalue(), media_type="text/csv")

    @app.get("/api/zabbix/history")
    async def zabbix_history_proxy(
        request: Request,
        item_ids: str,
        limit: int = 100,
        time_from: int | None = None,
        time_till: int | None = None,
    ):
        """Proxy to Zabbix history.get (read-only)."""
        # Covered by AuthGateMiddleware: these two proxy the Zabbix API using the
        # server's own token, so an anonymous caller could read the whole
        # monitoring dataset through them without having a Zabbix account.
        
        from .settings import load_settings
        from .integrations.zabbix_client import ZabbixClient
        settings = load_settings()
        if not settings.zabbix_url or not settings.zabbix_api_token:
            raise HTTPException(status_code=503, detail="Zabbix not configured")
        
        client = ZabbixClient(settings.zabbix_url, settings.zabbix_api_token)
        try:
            ids = item_ids.split(",")
            # Try unsigned (3) first (common for status), then float (0)
            data = client.get_history(ids, limit=limit, time_from=time_from, time_till=time_till, history_type=3)
            if not data:
                data = client.get_history(ids, limit=limit, time_from=time_from, time_till=time_till, history_type=0)
            
            # Ensure we always return a list, never None
            return {"history": data if data else []}
        except Exception as e:
            print(f"DEBUG: Zabbix proxy error: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/zabbix/items")
    async def zabbix_items_list(request: Request):
        """Fetch all available Zabbix items for charting."""
        # Covered by AuthGateMiddleware: these two proxy the Zabbix API using the
        # server's own token, so an anonymous caller could read the whole
        # monitoring dataset through them without having a Zabbix account.
            
        from .settings import load_settings
        from .integrations.zabbix_client import ZabbixClient
        settings = load_settings()
        if not settings.zabbix_url or not settings.zabbix_api_token:
            raise HTTPException(status_code=503, detail="Zabbix not configured")
        
        client = ZabbixClient(settings.zabbix_url, settings.zabbix_api_token)
        try:
            items = client.get_all_items(limit=500)
            # Format for frontend: include host name and item name
            formatted = []
            if items:  # Check if items is not None
                for item in items:
                    host_name = item.get("hosts", [{}])[0].get("name", "Unknown") if item.get("hosts") else "Unknown"
                    formatted.append({
                        "itemid": item["itemid"],
                        "name": f"{host_name}: {item['name']}",
                        "key_": item["key_"]
                    })
            return {"items": formatted}
        except Exception as e:
            print(f"DEBUG: Zabbix items fetch error: {e}")
            raise HTTPException(status_code=500, detail=str(e))


    @app.get("/admin/audit", response_class=HTMLResponse)
    async def admin_audit(request: Request, q: str | None = None, action: str | None = None, page: int = 1, page_size: int = 200) -> HTMLResponse:
        if not is_admin(request):
            raise HTTPException(status_code=403, detail="Admin required")
        from sqlalchemy import text
        from fastapi.templating import Jinja2Templates
        page = max(1, int(page))
        page_size = max(50, min(int(page_size), 1000))
        off = (page - 1) * page_size
        where = ["1=1"]
        params: Dict[str, Any] = {}
        if action:
            where.append("action = :action")
            params["action"] = action
        if q:
            where.append("user_id IN (SELECT id FROM users WHERE email ILIKE :q OR subject ILIKE :q)")
            params["q"] = f"%{q}%"
        count_sql = text("SELECT COUNT(*) FROM audit_events WHERE " + " AND ".join(where))
        sql = text("SELECT ts, user_id, action, target FROM audit_events WHERE " + " AND ".join(where) + " ORDER BY ts DESC LIMIT :lim OFFSET :off")
        from .db import get_engine
        with get_engine().connect() as c:
            total = int(c.execute(count_sql, params).scalar() or 0)
            rows = c.execute(sql, {**params, "lim": page_size, "off": off}).fetchall()
        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        has_prev = page > 1
        has_next = off + len(rows) < total
        return templates.TemplateResponse("admin_audit.html", {"request": request, "is_admin": True, "rows": rows, "q": q or "", "action": action or "", "page": page, "page_size": page_size, "has_prev": has_prev, "has_next": has_next, "total": total})

    # --- WebSocket: streaming chat ---
    @app.websocket("/ws/chat")
    async def ws_chat(ws: WebSocket):
        await ws.accept()
        try:
            data = await ws.receive_json()
            text = (data.get("input") or "").strip()
            if not text:
                await ws.send_json({"error": "empty input"})
                await ws.close()
                return
            meta = {"site": data.get("site") or (data.get("context") or {}).get("site")}
            async for ev in agent.stream_chat(text, meta=meta):
                # Attach session user to pending actions if any
                if ev.get("approval_required") and ev.get("action_id"):
                    try:
                        from .db import get_user_by_identity
                        sub = ws.cookies.get("session")  # not reliable; skip
                    except Exception:
                        pass
                await ws.send_json(ev)
        except WebSocketDisconnect:
            return
        except Exception as e:
            await ws.send_json({"error": str(e)})
        finally:
            await ws.close()

    # Approvals
    @app.post("/actions/approve")
    async def approve_action(request: Request, action_id: int = Form(...), approve: int = Form(...)) -> Dict[str, Any]:
        if not is_admin(request):
            raise HTTPException(status_code=403, detail="Admin required")
        from .db import approve_pending_action, execute_pending_action, get_pending_action, log_audit
        out = approve_pending_action(action_id, approved=bool(approve), result=None)
        # Broadcast approved state before execution
        try:
            await _broadcast_action(app, {"event": "action_update", "action": out})
        except Exception:
            pass
        # On approve, execute the action via the act tool handler
        if bool(approve):
            try:
                pa = get_pending_action(action_id)
                if not pa:
                    raise ValueError("pending action not found")
                tool_name = pa["tool"]
                params = pa["params"] or {}
                tool = registry.get(tool_name)
                if not tool:
                    raise ValueError("tool not registered")
                result = tool.handler(**params)
                out = execute_pending_action(action_id, result=result)
            except Exception as e:
                out = {"id": action_id, "status": "error", "error": str(e)}
        # Broadcast update to action sockets
        try:
            payload = {"event": "action_update", "action": out}
            await _broadcast_action(app, payload)
        except Exception:
            pass
        try:
            log_audit(_current_user_id(request), "approve_action", target=str(action_id), meta={"approved": bool(approve), "status": out.get("status")})
        except Exception:
            logging.getLogger(__name__).warning(
                "audit write failed for approve_action", exc_info=True)
        return out

    @app.post("/actions/retry")
    async def retry_action(request: Request, action_id: int = Form(...)) -> Dict[str, Any]:
        if not is_admin(request):
            raise HTTPException(status_code=403, detail="Admin required")
        from .db import get_pending_action, execute_pending_action, log_audit
        pa = get_pending_action(action_id)
        if not pa:
            raise HTTPException(status_code=404, detail="Not found")
        if pa["status"] not in ("approved", "error"):
            raise HTTPException(status_code=400, detail="Only approved/error actions can be retried")
        tool = registry.get(pa["tool"]) if pa.get("tool") else None
        if not tool:
            raise HTTPException(status_code=400, detail="Tool not registered")
        # Broadcast execution started
        try:
            await _broadcast_action(app, {"event": "action_update", "action": {"id": action_id, "status": "executing"}})
        except Exception:
            pass
        result = tool.handler(**(pa.get("params") or {}))
        out = execute_pending_action(action_id, result=result)
        try:
            log_audit(_current_user_id(request), "retry_action", target=str(action_id), meta={"status": out.get("status")})
        except Exception:
            logging.getLogger(__name__).warning(
                "audit write failed for retry_action", exc_info=True)
        try:
            await _broadcast_action(app, {"event": "action_update", "action": out})
        except Exception: pass
        return out

    @app.websocket("/ws/actions")
    async def ws_actions(ws: WebSocket):
        await ws.accept()
        app.state.action_sockets.add(ws)
        try:
            while True:
                # keepalive; not expecting client messages
                await ws.receive_text()
        except Exception:
            pass
        finally:
            try:
                app.state.action_sockets.discard(ws)
            except Exception:
                pass

    async def _broadcast_action(app: FastAPI, payload: Dict[str, Any]):
        dead = []
        for sock in list(app.state.action_sockets):
            try:
                await sock.send_json(payload)
            except Exception:
                dead.append(sock)
        for sock in dead:
            try:
                app.state.action_sockets.discard(sock)
            except Exception:
                pass

    @app.get("/actions/pending")
    async def pending_actions(status: str | None = None, limit: int = 100) -> Dict[str, Any]:
        from .db import list_pending_actions
        items = list_pending_actions(status=status, limit=min(max(limit, 1), 1000))
        return {"items": items}

    # --- STT forwarder ---
    @app.post("/stt")
    async def stt_endpoint(request: Request) -> Dict[str, Any]:
        stt_url = getattr(settings, 'stt_base_url', None) or os.getenv("STT_BASE_URL")
        if not stt_url:
            raise HTTPException(status_code=501, detail="STT not configured")
        form = await request.form()
        file = form.get("audio")
        if not file:
            raise HTTPException(status_code=400, detail="Missing 'audio' file")
        filename = getattr(file, "filename", "audio.webm")
        content = await file.read()
        # Forward as multipart to external STT service at /stt
        import httpx
        stt_endpoint = stt_url.rstrip("/") + "/stt"
        files = {"audio": (filename, content, "application/octet-stream")}
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(stt_endpoint, files=files)
            resp.raise_for_status()
            data = resp.json()
        return data

    @app.post("/tts")
    async def tts_endpoint(payload: Dict[str, Any]) -> Response:
        tts_url = getattr(settings, 'tts_base_url', None) or os.getenv("TTS_BASE_URL")
        
        # 1. Use configured external TTS (e.g., custom piper/coqui container)
        if tts_url:
            import httpx
            tts_endpoint = tts_url.rstrip("/") + "/tts"
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(tts_endpoint, json=payload)
                resp.raise_for_status()
                return Response(content=resp.content, media_type=resp.headers.get("content-type", "audio/wav"))

        # 2. Fallback to Edge TTS (High quality, free, no auth required)
        try:
            import edge_tts
            import tempfile
            
            text = payload.get("text", "")
            if not text:
                raise HTTPException(status_code=400, detail="No text provided")
                
            # Voices: en-US-AriaNeural, en-US-GuyNeural, en-US-ChristopherNeural, en-US-EricNeural
            voice = payload.get("voice", "en-US-AriaNeural") 
            communicate = edge_tts.Communicate(text, voice)
            
            # Save to temporary file then read back
            # (edge-tts doesn't support direct bytes stream easily yet)
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
                tmp_path = tmp.name
                
            await communicate.save(tmp_path)
            
            with open(tmp_path, "rb") as f:
                data = f.read()
                
            try:
                os.unlink(tmp_path)
            except:
                pass
                
            return Response(content=data, media_type="audio/mpeg")
            
        except ImportError:
            raise HTTPException(status_code=501, detail="TTS not configured and edge-tts not installed")
        except Exception as e:
            print(f"TTS Error: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    # --- Minimal Web UI for settings ---
    @app.get("/ui", response_class=HTMLResponse)
    async def ui(request: Request) -> HTMLResponse:
        from fastapi.templating import Jinja2Templates

        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        return templates.TemplateResponse(
            "ui.html",
            {
                "request": request,
                "is_admin": is_admin(request),
                "settings": settings,
                "effective": effective_config(settings),
                "zabbix_preview": request.session.get("zabbix_preview"),
                "sandvine_preview": request.session.get("sandvine_preview"),
                "correlate_preview": request.session.get("correlate_preview"),
            },
        )

    @app.post("/ui/save")
    async def ui_save(
        request: Request,
        admin_token: str = Form(""),
        zabbix_token: str = Form(""),
        zabbix_url: str = Form(""),
        zabbix_api_token: str = Form(""),
        sandvine_token: str = Form(""),
        log_format: str = Form(""),
        log_level: str = Form(""),
        llm_provider: str = Form("") ,
        llm_base_url: str = Form(""),
        llm_model: str = Form(""),
        llm_max_tokens: int = Form(0),
        llm_temperature: float = Form(0.0),
        stt_base_url: str = Form(""),
        tts_base_url: str = Form(""),
        z_device_id: str = Form("host"),
        z_problem: str = Form("name"),
        z_severity: str = Form("severity"),
        z_status: str = Form("status"),
        z_ts: str = Form("ts"),
        z_date: str = Form("date"),
        z_time: str = Form("time"),
        s_device_id: str = Form("device_id"),
        s_ts: str = Form("ts"),
        s_traffic: str = Form("traffic_bps"),
        s_latency: str = Form("latency_ms"),
        s_loss: str = Form("packet_loss"),
        # Calix configuration
        calix_platform: str = Form(""),
        calix_cloud_client_id: str = Form(""),
        calix_cloud_client_secret: str = Form(""),
        calix_cloud_base_url: str = Form(""),
        calix_cms_username: str = Form(""),
        calix_cms_password: str = Form(""),
        calix_cms_base_url: str = Form(""),
        calix_smx_api_token: str = Form(""),
        calix_smx_base_url: str = Form(""),
        # Cambium configuration
        cambium_api_token: str = Form(""),
        cambium_base_url: str = Form(""),
    ) -> RedirectResponse:
        require_admin_ui(request, admin_token)
        settings.zabbix_token = zabbix_token
        settings.zabbix_url = zabbix_url
        settings.zabbix_api_token = zabbix_api_token
        settings.sandvine_token = sandvine_token
        # Logging knobs
        settings.log_format = (log_format or settings.log_format)
        settings.log_level = (log_level or settings.log_level)
        # LLM knobs (non-secret)
        settings.llm_provider = (llm_provider or None)
        settings.llm_base_url = (llm_base_url or None)
        settings.llm_model = (llm_model or None)
        settings.llm_max_tokens = (llm_max_tokens or None)
        settings.llm_temperature = (llm_temperature or None)
        # Speech services
        settings.stt_base_url = (stt_base_url or settings.stt_base_url)
        settings.tts_base_url = (tts_base_url or settings.tts_base_url)
        settings.zabbix_mapping.device_id = z_device_id
        settings.zabbix_mapping.problem = z_problem
        settings.zabbix_mapping.severity = z_severity
        settings.zabbix_mapping.status = z_status
        settings.zabbix_mapping.ts = z_ts
        settings.zabbix_mapping.date = z_date
        settings.zabbix_mapping.time = z_time
        settings.sandvine_mapping.device_id = s_device_id
        settings.sandvine_mapping.ts = s_ts
        settings.sandvine_mapping.traffic_bps = s_traffic
        settings.sandvine_mapping.latency_ms = s_latency
        settings.sandvine_mapping.packet_loss = s_loss
        # Calix configuration
        settings.calix_platform = calix_platform or None
        settings.calix_cloud_client_id = calix_cloud_client_id or None
        settings.calix_cloud_client_secret = calix_cloud_client_secret or None
        settings.calix_cloud_base_url = calix_cloud_base_url or None
        settings.calix_cms_username = calix_cms_username or None
        settings.calix_cms_password = calix_cms_password or None
        settings.calix_cms_base_url = calix_cms_base_url or None
        settings.calix_smx_api_token = calix_smx_api_token or None
        settings.calix_smx_base_url = calix_smx_base_url or None
        # Cambium configuration
        settings.cambium_api_token = cambium_api_token or None
        settings.cambium_base_url = cambium_base_url or None
        save_settings(settings)
        # Reconfigure LLM client live (safe: config-only)
        try:
            new_cfg = build_llm_config_from_settings(settings)
            llm.cfg = new_cfg
        except Exception:
            pass
        # Re-apply logging live
        try:
            _apply_logging(settings)
        except Exception:
            pass
        try:
            from .db import get_user_by_identity, log_audit
            sub = request.session.get("auth_sub")
            prov = request.session.get("auth_provider")
            if sub and prov:
                u = get_user_by_identity(sub, prov)
                if u:
                    log_audit(u.id, "settings_save", target="/ui/save")
        except Exception:
            pass
        return RedirectResponse(url="/ui", status_code=303)

    @app.post("/ui/reset")
    async def ui_reset(request: Request, admin_token: str = Form("")) -> RedirectResponse:
        # Admin/Token check
        require_admin_ui(request, admin_token)
        # Clear non-secret settings to fallback to env defaults
        settings.llm_provider = None
        settings.llm_base_url = None
        settings.llm_model = None
        settings.llm_max_tokens = None
        settings.llm_temperature = None
        settings.log_format = None
        settings.log_level = None
        save_settings(settings)
        # Reconfigure clients
        try:
            new_cfg = build_llm_config_from_settings(settings)
            llm.cfg = new_cfg
        except Exception:
            pass
        try:
            _apply_logging(settings)
        except Exception:
            pass
        # Audit
        try:
            from .db import get_user_by_identity, log_audit
            sub = request.session.get("auth_sub")
            prov = request.session.get("auth_provider")
            if sub and prov:
                u = get_user_by_identity(sub, prov)
                if u:
                    log_audit(u.id, "settings_reset", target="/ui/reset")
        except Exception:
            pass
        return RedirectResponse(url="/ui", status_code=303)

    @app.get("/debug/config")
    async def debug_config(request: Request) -> Dict[str, Any]:
        # Leaks the effective configuration (URLs, provider choices, which secrets
        # are set), so it is for admins only.
        require_admin(request)
        cfg = effective_config(settings)
        # Add masked hints for other sensitive envs
        cfg["secrets"] = {
            "LLM_API_KEY": bool(os.getenv("LLM_API_KEY")),
            "ENTRA_CLIENT_SECRET": bool(os.getenv("ENTRA_CLIENT_SECRET")),
        }
        return cfg

    # --- Profile HTML UI ---
    @app.get("/profile", response_class=HTMLResponse)
    async def profile_page(request: Request) -> HTMLResponse:
        from fastapi.templating import Jinja2Templates
        from .db import get_or_create_profile
        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        # Resolve user id
        uid = None
        prof = {"display_name": None, "timezone": None, "locale": None}
        events = []
        try:
            from .db import get_user_by_identity
            sub = request.session.get("auth_sub")
            prov = request.session.get("auth_provider")
            if sub and prov:
                u = get_user_by_identity(sub, prov)
                if u:
                    uid = u.id
                    prof = get_or_create_profile(uid)
        except Exception:
            pass
        # Load audit events
        try:
            from sqlalchemy import text
            from .db import get_engine
            if uid:
                q = text("SELECT ts, action, target FROM audit_events WHERE user_id = :uid ORDER BY ts DESC LIMIT 20")
                with get_engine().connect() as c:
                    rows = c.execute(q, {"uid": uid}).fetchall()
                events = [{"ts": str(r[0]), "action": r[1], "target": r[2]} for r in rows]
        except Exception:
            pass
        return templates.TemplateResponse(
            "profile.html",
            {
                "request": request,
                "is_admin": is_admin(request),
                "profile": prof,
                "events": events,
                "auth_user": request.session.get("auth_user"),
                "auth_role": request.session.get("auth_role"),
                "auth_provider": request.session.get("auth_provider", "local"),
            },
        )

    @app.post("/profile")
    async def profile_save(request: Request, display_name: str = Form(""), timezone: str = Form(""), locale: str = Form("")) -> RedirectResponse:
        try:
            from .db import get_user_by_identity, update_profile, log_audit
            sub = request.session.get("auth_sub")
            prov = request.session.get("auth_provider")
            if sub and prov:
                u = get_user_by_identity(sub, prov)
                if u:
                    update_profile(u.id, {"display_name": display_name or None, "timezone": timezone or None, "locale": locale or None})
                    log_audit(u.id, "profile_update", target="/profile")
        except Exception:
            pass
        return RedirectResponse(url="/profile", status_code=303)

    @app.post("/ui/test/zabbix")
    async def ui_test_zabbix(request: Request, admin_token: str = Form(""), payload: str = Form("")) -> RedirectResponse:
        require_admin_ui(request, admin_token)
        import json
        try:
            data = json.loads(payload)
            events = parse_zabbix_webhook(data, mapping=settings.zabbix_mapping)
            request.session["zabbix_preview"] = [e.model_dump() for e in events]
        except Exception as e:
            request.session["zabbix_preview"] = {"error": str(e)}
        return RedirectResponse(url="/ui", status_code=303)

    @app.post("/ui/test/sandvine")
    async def ui_test_sandvine(request: Request, admin_token: str = Form(""), payload: str = Form("")) -> RedirectResponse:
        require_admin_ui(request, admin_token)
        import json
        try:
            data = json.loads(payload)
            parsed = parse_sandvine_metrics(data, mapping=settings.sandvine_mapping)
            request.session["sandvine_preview"] = [m.model_dump() for m in parsed]
        except Exception as e:
            request.session["sandvine_preview"] = {"error": str(e)}
        return RedirectResponse(url="/ui", status_code=303)

    @app.post("/ui/correlate")
    async def ui_correlate(request: Request, admin_token: str = Form(""), site_map: str = Form("{}"), window_sec: int = Form(300)) -> RedirectResponse:
        require_admin_ui(request, admin_token)

    # --- Charts API (initial) ---
    # --- Helper for Smart Mocking ---
    def has_real_data(table_model) -> bool:
        """Check if a table has any data to decide between mock and real data."""
        if not db_ok:
            return False
        try:
            from sqlalchemy import select
            from sqlalchemy.orm import Session
            from .db import get_engine
            with Session(get_engine()) as session:
                # Just check if there is at least one row
                return session.execute(select(table_model).limit(1)).first() is not None
        except Exception:
            return False

    # --- Charts API (initial) ---
    @app.get("/charts/traffic")
    async def charts_traffic(site: str | None = None, window_minutes: int = 60) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import SandvineMetricModel
        
        # Smart Mocking: Check if we have real data
        if not has_real_data(SandvineMetricModel):
            from .mock_data import mock_traffic_data
            return mock_traffic_data(window_minutes)
            
        # Use raw SQL for portability (SQLite/Postgres)
        q = text(
            """
            SELECT strftime('%Y-%m-%dT%H:%M:00', ts) AS bucket,
                   SUM(traffic_bps) AS traffic_bps
            FROM sandvine_metrics
            WHERE ts >= datetime('now', :neg)
            GROUP BY bucket
            ORDER BY bucket
            """
        ) if os.getenv("DATABASE_URL", "sqlite").startswith("sqlite") else text(
            """
            SELECT to_char(date_trunc('minute', ts), 'YYYY-MM-DD"T"HH24:MI:00') AS bucket,
                   SUM(traffic_bps) AS traffic_bps
            FROM sandvine_metrics
            WHERE ts >= now() - (:mins || ' minutes')::interval
            GROUP BY 1
            ORDER BY 1
            """
        )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes}).fetchall()
        data = [[r[0], float(r[1])] for r in rows]
        return {"series": [{"name": "aggregate", "data": data}]}

    @app.get("/charts/llm/throughput")
    async def charts_llm_throughput(window_minutes: int = 60) -> Dict[str, Any]:
        from sqlalchemy import text
        if not db_ok:
            return {"series": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            q = text(
                """
                SELECT strftime('%Y-%m-%dT%H:%M:00', ts) AS bucket, COUNT(*)
                FROM llm_logs
                WHERE ts >= datetime('now', :neg)
                GROUP BY bucket
                ORDER BY bucket
                """
            )
        else:
            q = text(
                """
                SELECT to_char(date_trunc('minute', ts), 'YYYY-MM-DD"T"HH24:MI:00') AS bucket, COUNT(*)
                FROM llm_logs
                WHERE ts >= now() - (:mins || ' minutes')::interval
                GROUP BY 1
                ORDER BY 1
                """
            )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes}).fetchall()
        data = [[r[0], int(r[1] or 0)] for r in rows]
        return {"series": [{"name": "requests/min", "data": data}]}

    @app.get("/charts/llm/latency")
    async def charts_llm_latency(window_minutes: int = 60) -> Dict[str, Any]:
        from sqlalchemy import text
        if not db_ok:
            return {"series": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            q = text(
                """
                SELECT strftime('%Y-%m-%dT%H:%M:00', ts) AS bucket, AVG(duration_ms)
                FROM llm_logs
                WHERE ts >= datetime('now', :neg)
                GROUP BY bucket
                ORDER BY bucket
                """
            )
        else:
            q = text(
                """
                SELECT to_char(date_trunc('minute', ts), 'YYYY-MM-DD"T"HH24:MI:00') AS bucket, AVG(duration_ms)
                FROM llm_logs
                WHERE ts >= now() - (:mins || ' minutes')::interval
                GROUP BY 1
                ORDER BY 1
                """
            )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes}).fetchall()
        data = [[r[0], float(r[1] or 0)] for r in rows]
        return {"series": [{"name": "avg latency (ms)", "data": data}]}

    @app.get("/charts/alarms")
    async def charts_alarms(window_minutes: int = 60) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import ZabbixEventModel
        
        # Smart Mocking
        if not has_real_data(ZabbixEventModel):
            from .mock_data import mock_alarms_data
            return mock_alarms_data(window_minutes)
            
        q = text(
            """
            SELECT severity, COUNT(*)
            FROM zabbix_events
            WHERE ts >= datetime('now', :neg)
            GROUP BY severity
            ORDER BY COUNT(*) DESC
            SELECT severity, COUNT(*)
            FROM zabbix_events
            WHERE ts >= datetime('now', :neg)
            GROUP BY severity
            ORDER BY COUNT(*) DESC
            """
        ) if os.getenv("DATABASE_URL", "sqlite").startswith("sqlite") else text(
            """
            SELECT severity, COUNT(*)
            FROM zabbix_events
            WHERE ts >= NOW() + (:neg || ' minutes')::INTERVAL
            GROUP BY severity
            ORDER BY COUNT(*) DESC
            """
        )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes}).fetchall()
        data = {str(r[0]): int(r[1]) for r in rows}
        return {"bars": data}

    @app.get("/charts/incidents/timeline")
    async def charts_incidents_timeline(window_minutes: int = 720) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import IncidentModel
        
        # Smart Mocking
        if not has_real_data(IncidentModel):
            from .mock_data import mock_incidents_timeline_data
            return mock_incidents_timeline_data()
            
        q = text(
            """
            SELECT site_id, window_start, window_end, severity
            FROM incidents
            WHERE window_start >= datetime('now', :neg)
            ORDER BY window_start DESC
            LIMIT 20
            """
        ) if os.getenv("DATABASE_URL", "sqlite").startswith("sqlite") else text(
            """
            SELECT site_id, window_start, window_end, severity
            FROM incidents
            WHERE window_start >= NOW() + (:neg || ' minutes')::INTERVAL
            ORDER BY window_start DESC
            LIMIT 20
            """
        )
        
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes}).fetchall()
            
        data = []
        for r in rows:
            data.append({
                "site": r[0],
                "start": r[1].isoformat() if r[1] else None,
                "end": r[2].isoformat() if r[2] else None,
                "severity": r[3]
            })
            
        return {"rows": data}

    @app.get("/charts/latency")
    async def charts_latency(site: str | None = None, window_minutes: int = 60) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import SandvineMetricModel
        
        # Smart Mocking
        if not has_real_data(SandvineMetricModel):
            from .mock_data import mock_latency_data
            return mock_latency_data(window_minutes)
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            q = text(
                """
                SELECT strftime('%Y-%m-%dT%H:%M:00', ts) AS bucket,
                       AVG(latency_ms) AS p50,
                       MAX(latency_ms) FILTER (WHERE 1) AS p95
                FROM sandvine_metrics
                WHERE ts >= datetime('now', :neg) AND latency_ms IS NOT NULL
                GROUP BY bucket
                ORDER BY bucket
                """
            )
        else:
            q = text(
                """
                SELECT to_char(date_trunc('minute', ts), 'YYYY-MM-DD"T"HH24:MI:00') AS bucket,
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms) AS p50,
                       percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95
                FROM sandvine_metrics
                WHERE ts >= now() - (:mins || ' minutes')::interval AND latency_ms IS NOT NULL
                GROUP BY 1
                ORDER BY 1
                """
            )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes}).fetchall()
        p50 = [[r[0], float(r[1] or 0)] for r in rows]
        p95 = [[r[0], float(r[2] or 0)] for r in rows]
        return {"series": [{"name": "p50", "data": p50}, {"name": "p95", "data": p95}]}

    async def charts_interfaces_top(window_minutes: int = 60, limit: int = 10) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import InterfaceStatsModel
        
        # Smart Mocking
        if not has_real_data(InterfaceStatsModel):
            from .mock_data import mock_interfaces_top_data
            return mock_interfaces_top_data(limit)
            
        if not db_ok:
            return {"rows": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            q = text(
                """
                SELECT device_id || ' ' || if_name AS iface,
                       AVG(in_bps + out_bps) AS avg_bps
                FROM interface_stats
                WHERE ts >= datetime('now', :neg)
                GROUP BY iface
                ORDER BY avg_bps DESC
                LIMIT :limit
                """
            )
        else:
            q = text(
                """
                SELECT device_id || ' ' || if_name AS iface,
                       AVG(in_bps + out_bps) AS avg_bps
                FROM interface_stats
                WHERE ts >= now() - (:mins || ' minutes')::interval
                GROUP BY 1
                ORDER BY 2 DESC
                LIMIT :limit
                """
            )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes, "limit": limit}).fetchall()
        return {"rows": [{"iface": r[0], "avg_bps": float(r[1] or 0)} for r in rows]}

    async def charts_errors_discards(window_minutes: int = 60, limit: int = 10) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import InterfaceStatsModel
        
        # Smart Mocking
        if not has_real_data(InterfaceStatsModel):
            from .mock_data import mock_errors_discards_data
            return mock_errors_discards_data(limit)
            
        if not db_ok:
            return {"rows": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            q = text(
                """
                SELECT device_id || ' ' || if_name AS iface,
                       AVG(in_err + out_err + in_disc + out_disc) AS err_disc
                FROM interface_stats
                WHERE ts >= datetime('now', :neg)
                GROUP BY iface
                ORDER BY err_disc DESC
                LIMIT :limit
                """
            )
        else:
            q = text(
                """
                SELECT device_id || ' ' || if_name AS iface,
                       AVG(in_err + out_err + in_disc + out_disc) AS err_disc
                FROM interface_stats
                WHERE ts >= now() - (:mins || ' minutes')::interval
                GROUP BY 1
                ORDER BY 2 DESC
                LIMIT :limit
                """
            )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes, "limit": limit}).fetchall()
        return {"rows": [{"iface": r[0], "err_disc": float(r[1] or 0)} for r in rows]}

    async def charts_availability(window_minutes: int = 60) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import SyntheticProbeModel
        
        # Smart Mocking
        if not has_real_data(SyntheticProbeModel):
            from .mock_data import mock_availability_data
            return mock_availability_data()
            
        if not db_ok:
            return {"rows": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            q = text(
                """
                SELECT target,
                       SUM(CASE WHEN status='up' THEN 1 ELSE 0 END)*100.0/COUNT(*) AS up_pct
                FROM synthetic
                WHERE ts >= datetime('now', :neg)
                GROUP BY target
                ORDER BY up_pct ASC
                """
            )
        else:
            q = text(
                """
                SELECT target,
                       SUM(CASE WHEN status='up' THEN 1 ELSE 0 END)*100.0/COUNT(*) AS up_pct
                FROM synthetic
                WHERE ts >= now() - (:mins || ' minutes')::interval
                GROUP BY 1
                ORDER BY 2 ASC
                """
            )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes}).fetchall()
        return {"rows": [{"target": r[0], "up_pct": float(r[1] or 0)} for r in rows]}

    @app.get("/charts/availability/heatmap")
    async def charts_availability_heatmap(window_hours: int = 24) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import SyntheticProbeModel
        
        # Smart Mocking
        if not has_real_data(SyntheticProbeModel):
            from .mock_data import mock_availability_heatmap_data
            return mock_availability_heatmap_data()
            
        if not db_ok:
            return {"sites": [], "matrix": [], "hours": []}
        sites_cfg = os.getenv("SITES_CONFIG", os.path.join(os.getcwd(), "data", "sites.yaml"))
        try:
            with open(sites_cfg, "r", encoding="utf-8") as f:
                sites_yaml = yaml.safe_load(f) or {}
        except FileNotFoundError:
            sites_yaml = {"sites": []}
        sites = sites_yaml.get("sites", [])
        site_targets = {s.get("id"): set(s.get("synthetic_targets", [])) for s in sites}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            q = text(
                """
                SELECT target, strftime('%Y-%m-%dT%H:00:00', ts) AS bucket,
                       SUM(CASE WHEN status='up' THEN 1 ELSE 0 END)*100.0/COUNT(*) AS up_pct
                FROM synthetic
                WHERE ts >= datetime('now', :neg)
                GROUP BY target, bucket
                """
            )
        else:
            q = text(
                """
                SELECT target, to_char(date_trunc('hour', ts), 'YYYY-MM-DD"T"HH24:00:00') AS bucket,
                       SUM(CASE WHEN status='up' THEN 1 ELSE 0 END)*100.0/COUNT(*) AS up_pct
                FROM synthetic
                WHERE ts >= now() - (:hours || ' hours')::interval
                GROUP BY 1, 2
                """
            )
        neg = f"-{window_hours} hours"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "hours": window_hours}).fetchall()
        # Build per-site per-hour matrix
        buckets = sorted({r[1] for r in rows})
        site_ids = [s.get("id") for s in sites]
        # Map target->site
        t2s = {}
        for sid, targets in site_targets.items():
            for t in targets:
                t2s.setdefault(t, set()).add(sid)
        # Aggregate rows to site/hour
        site_hour = { (sid, b): [] for sid in site_ids for b in buckets }
        for target, b, up in rows:
            for sid in t2s.get(str(target), []) | t2s.get(target, set()):
                site_hour.setdefault((sid, b), []).append(float(up or 0))
        # Compute average per site-hour
        matrix = []
        for sid in site_ids:
            row = []
            for b in buckets:
                vals = site_hour.get((sid, b), [])
                row.append(sum(vals)/len(vals) if vals else None)
            matrix.append(row)
        return {"sites": site_ids, "hours": buckets, "matrix": matrix}

    # --- Flow ingest + charts ---
    @app.post("/ingest/flow")
    async def ingest_flow(payload: Any, x_token: str | None = Header(default=None)) -> Dict[str, Any]:
        # Shares the Sandvine feed's token. Required, not optional: see the note in
        # /ingest/sandvine.
        secret = settings.sandvine_token or os.getenv("SANDVINE_INGEST_TOKEN")
        if not secret:
            # Was fail-open: with no token configured anyone could post telemetry
            # that the correlation and remediation paths act on.
            raise HTTPException(status_code=500, detail="Ingest token not configured")
        if x_token != secret:
            raise HTTPException(status_code=401, detail="Unauthorized")
        if not isinstance(payload, list):
            raise HTTPException(status_code=400, detail="Expected array of flow summaries")
        from datetime import datetime
        from .db import get_engine, FlowSummaryModel
        from sqlalchemy.orm import Session
        count = 0
        engine = get_engine()
        from .utils.asn_resolver import ip_to_asn
        from .utils.app_categorizer import app_to_category
        with Session(engine) as s:
            for it in payload:
                try:
                    ts = it.get("ts")
                    # Resolve ASNs from IPs if missing and mapping available
                    src_asn = it.get("src_asn")
                    dst_asn = it.get("dst_asn")
                    if (src_asn is None or dst_asn is None) and (it.get("src_ip") or it.get("dst_ip")):
                        if src_asn is None and it.get("src_ip"):
                            r = ip_to_asn(str(it.get("src_ip")))
                            if r: src_asn = r[0]
                        if dst_asn is None and it.get("dst_ip"):
                            r = ip_to_asn(str(it.get("dst_ip")))
                            if r: dst_asn = r[0]
                    # Normalize app string and allow categorization
                    app = it.get("app")
                    if isinstance(app, str):
                        app = app.lower().strip()
                    s.add(FlowSummaryModel(
                        ts=datetime.fromisoformat(ts) if isinstance(ts, str) else ts,
                        site_id=it.get("site_id"),
                        src_asn=src_asn,
                        dst_asn=dst_asn,
                        app=app,
                        bytes=float(it.get("bytes", 0)),
                        packets=float(it.get("packets", 0)) if it.get("packets") is not None else None,
                        direction=it.get("direction"),
                    ))
                    count += 1
                except Exception:
                    continue
            s.commit()
        return {"accepted": count}

    async def charts_flow_top_apps(window_minutes: int = 60, limit: int = 10, direction: str = "all", site: str | None = None, group_by: str = "category") -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import FlowSummaryModel
        
        # Smart Mocking
        if not has_real_data(FlowSummaryModel):
            from .mock_data import mock_flow_top_apps_data
            return mock_flow_top_apps_data()
            
        if not db_ok:
            return {"rows": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        base = "FROM flow_summary WHERE ts >= {} AND app IS NOT NULL".format(
            "datetime('now', :neg)" if is_sqlite else "now() - (:mins || ' minutes')::interval"
        )
        if site:
            base += " AND site_id = :site"
        if direction != "all":
            base += " AND direction = :direction"
        sel = (
            "SELECT app, SUM(bytes) AS bytes " + base + " GROUP BY app ORDER BY bytes DESC LIMIT :limit"
        )
        q = text(sel)
        mins = -window_minutes
        params = {"neg": f"{mins} minutes", "mins": window_minutes, "limit": limit, "site": site, "direction": direction}
        from .db import get_engine
        from .utils.app_categorizer import app_to_category
        with get_engine().connect() as c:
            rows = c.execute(q, params).fetchall()
        if group_by == "app":
            return {"rows": [{"app": r[0], "bytes": float(r[1] or 0)} for r in rows]}
        # Fold by category
        agg: dict[str, float] = {}
        for r in rows:
            cat = app_to_category(str(r[0]))
            agg[cat] = agg.get(cat, 0.0) + float(r[1] or 0)
        top = sorted(agg.items(), key=lambda x: x[1], reverse=True)[:limit]
        return {"rows": [{"category": k, "bytes": v} for k, v in top]}

    async def charts_flow_top_asn(window_minutes: int = 60, limit: int = 10, direction: str = "all", role: str = "dst", site: str | None = None, include_names: int = 1) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import FlowSummaryModel
        
        # Smart Mocking
        if not has_real_data(FlowSummaryModel):
            from .mock_data import mock_flow_top_asn_data
            return mock_flow_top_asn_data()
            
        if not db_ok:
            return {"rows": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        col = "dst_asn" if role == "dst" else "src_asn"
        base = f"FROM flow_summary WHERE ts >= {{}} AND {col} IS NOT NULL".format(
            "datetime('now', :neg)" if is_sqlite else "now() - (:mins || ' minutes')::interval"
        )
        if site:
            base += " AND site_id = :site"
        if direction != "all":
            base += " AND direction = :direction"
        sel = (
            f"SELECT {col} AS asn, SUM(bytes) AS bytes " + base + f" GROUP BY {col} ORDER BY bytes DESC LIMIT :limit"
        )
        q = text(sel)
        mins = -window_minutes
        params = {"neg": f"{mins} minutes", "mins": window_minutes, "limit": limit, "site": site, "direction": direction}
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, params).fetchall()
        out = []
        for r in rows:
            if r[0] is None:
                continue
            asn = int(r[0])
            item = {"asn": asn, "bytes": float(r[1] or 0)}
            if include_names:
                item["label"] = _asn_label(asn)
            out.append(item)
        return {"rows": out}

    async def charts_flow_sankey(window_minutes: int = 60, site: str | None = None, mode: str = "app_to_asn", include_names: int = 1, group_apps: str = "category") -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import FlowSummaryModel
        
        # Smart Mocking
        if not has_real_data(FlowSummaryModel):
            from .mock_data import mock_sankey_data
            return mock_sankey_data(window_minutes)
            
        if not db_ok:
            return {"nodes": [], "links": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        base = "FROM flow_summary WHERE ts >= {}".format(
            "datetime('now', :neg)" if is_sqlite else "now() - (:mins || ' minutes')::interval"
        )
        if site:
            base += " AND site_id = :site"
        if mode == "app_to_asn":
            sel = "SELECT app, dst_asn, SUM(bytes) AS bytes " + base + " AND app IS NOT NULL AND dst_asn IS NOT NULL GROUP BY app, dst_asn ORDER BY bytes DESC LIMIT 100"
        else:
            sel = "SELECT src_asn, app, SUM(bytes) AS bytes " + base + " AND src_asn IS NOT NULL AND app IS NOT NULL GROUP BY src_asn, app ORDER BY bytes DESC LIMIT 100"
        q = text(sel)
        mins = -window_minutes
        params = {"neg": f"{mins} minutes", "mins": window_minutes, "site": site}
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, params).fetchall()
        nodes_set = set()
        links = []
        from .utils.app_categorizer import app_to_category
        for a, b, val in rows:
            an = str(a)
            bn = str(b)
            if mode == "app_to_asn" and group_apps == "category":
                an = app_to_category(an)
            if include_names and mode == "app_to_asn":
                # b is ASN
                try:
                    bn = _asn_label(int(b))
                except Exception:
                    pass
            if include_names and mode != "app_to_asn":
                # a is ASN
                try:
                    an = _asn_label(int(a))
                except Exception:
                    pass
            nodes_set.add(an)
            nodes_set.add(bn)
            links.append({"source": an, "target": bn, "value": float(val or 0)})
        nodes = [{"name": n} for n in nodes_set]
        return {"nodes": nodes, "links": links}

    @app.get("/charts/sites/map")
    async def charts_sites_map(window_minutes: int = 60) -> Dict[str, Any]:
        from .db import SyntheticProbeModel
        
        # Smart Mocking
        if not has_real_data(SyntheticProbeModel):
            from .mock_data import mock_sites_map_data
            return mock_sites_map_data()
            
        # Load sites
        sites_cfg = os.getenv("SITES_CONFIG", os.path.join(os.getcwd(), "data", "sites.yaml"))
        try:
            with open(sites_cfg, "r", encoding="utf-8") as f:
                sites_yaml = yaml.safe_load(f) or {}
        except FileNotFoundError:
            sites_yaml = {"sites": []}
        sites = sites_yaml.get("sites", [])
        links = sites_yaml.get("links", [])
        if not db_ok:
            return {"sites": sites}
        # Compute availability per site from synthetic targets
        from sqlalchemy import text
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            qsyn = text(
                """
                SELECT target,
                       SUM(CASE WHEN status='up' THEN 1 ELSE 0 END)*100.0/COUNT(*) AS up_pct
                FROM synthetic
                WHERE ts >= datetime('now', :neg)
                GROUP BY target
                """
            )
            qalm = text(
                """
                SELECT device_id, severity, COUNT(*)
                FROM zabbix_events
                WHERE ts >= datetime('now', :neg)
                GROUP BY device_id, severity
                """
            )
        else:
            qsyn = text(
                """
                SELECT target,
                       SUM(CASE WHEN status='up' THEN 1 ELSE 0 END)*100.0/COUNT(*) AS up_pct
                FROM synthetic
                WHERE ts >= now() - (:mins || ' minutes')::interval
                GROUP BY 1
                """
            )
            qalm = text(
                """
                SELECT device_id, severity, COUNT(*)
                FROM zabbix_events
                WHERE ts >= now() - (:mins || ' minutes')::interval
                GROUP BY 1,2
                """
            )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows_syn = c.execute(qsyn, {"neg": neg, "mins": window_minutes}).fetchall()
            rows_alm = c.execute(qalm, {"neg": neg, "mins": window_minutes}).fetchall()
        # Build maps
        syn = {str(r[0]): float(r[1] or 0) for r in rows_syn}
        dev_sev: dict[str, dict[str, int]] = {}
        for dev, sev, cnt in rows_alm:
            dev_sev.setdefault(str(dev), {}).setdefault(str(sev), 0)
            dev_sev[str(dev)][str(sev)] += int(cnt)
        # Aggregate per site
        out = []
        for s in sites:
            sid = s.get("id")
            lat, lon = s.get("lat"), s.get("lon")
            name = s.get("name", sid)
            targets = s.get("synthetic_targets", [])
            devices = s.get("devices", [])
            avgs = [syn.get(str(t), syn.get(t)) for t in targets]
            avgs = [v for v in avgs if v is not None]
            avail = sum(avgs)/len(avgs) if avgs else None
            alarms = {}
            for d in devices:
                for sev, cnt in (dev_sev.get(str(d), {}) or {}).items():
                    alarms[sev] = alarms.get(sev, 0) + cnt
            out.append({
                "id": sid, "name": name, "lat": lat, "lon": lon,
                "availability": avail, "alarms": alarms
            })
        # Build link overlays
        out_links = []
        # Helper to find site coords by id
        site_by_id = {s.get("id"): s for s in sites}
        from .db import get_engine
        for l in links:
            try:
                a = site_by_id.get(l.get("a_site"))
                b = site_by_id.get(l.get("b_site"))
                if not a or not b:
                    continue
                cap = float(l.get("capacity_mbps") or 0)
                util_pct = None
                if l.get("ifaces") and db_ok and cap > 0:
                    from sqlalchemy import text
                    is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
                    if is_sqlite:
                        q = text(
                            """
                            SELECT AVG(in_bps + out_bps) FROM interface_stats
                            WHERE ts >= datetime('now', :neg)
                              AND device_id = :dev AND if_name = :ifn
                            """
                        )
                    else:
                        q = text(
                            """
                            SELECT AVG(in_bps + out_bps) FROM interface_stats
                            WHERE ts >= now() - (:mins || ' minutes')::interval
                              AND device_id = :dev AND if_name = :ifn
                            """
                        )
                    mins = -window_minutes
                    neg = f"{mins} minutes"
                    total_bps = 0.0
                    with get_engine().connect() as c:
                        for end_key in ("a_end", "b_end"):
                            for entry in (l.get("ifaces", {}).get(end_key) or []):
                                dev = entry.get("device")
                                for ifn in (entry.get("interfaces") or []):
                                    row = c.execute(q, {"neg": neg, "mins": window_minutes, "dev": dev, "ifn": ifn}).fetchone()
                                    avg_bps = float(row[0] or 0)
                                    total_bps += avg_bps
                    # Assume duplex capacity (two directions) if both ends listed; use cap Mbps -> bps
                    cap_bps = cap * 1_000_000.0
                    if cap_bps > 0:
                        util_pct = (total_bps / cap_bps) * 100.0
                out_links.append({
                    "id": l.get("id"),
                    "a": {"id": a.get("id"), "lat": a.get("lat"), "lon": a.get("lon")},
                    "b": {"id": b.get("id"), "lat": b.get("lat"), "lon": b.get("lon")},
                    "capacity_mbps": cap,
                    "util_pct": util_pct,
                })
            except Exception:
                continue
        return {"sites": out, "links": out_links}

    async def charts_bgp_sessions(window_minutes: int = 60) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import RoutingStateModel
        
        # Smart Mocking
        if not has_real_data(RoutingStateModel):
            from .mock_data import mock_bgp_sessions_data
            return mock_bgp_sessions_data()
            
        if not db_ok:
            return {"rows": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            q = text(
                """
                SELECT device_id, SUM(CASE WHEN state='up' THEN 1 ELSE 0 END) AS up,
                       SUM(CASE WHEN state!='up' THEN 1 ELSE 0 END) AS down
                FROM routing_state
                WHERE proto='bgp' AND ts >= datetime('now', :neg)
                GROUP BY device_id
                ORDER BY down DESC, device_id
                """
            )
        else:
            q = text(
                """
                SELECT device_id, SUM(CASE WHEN state='up' THEN 1 ELSE 0 END) AS up,
                       SUM(CASE WHEN state!='up' THEN 1 ELSE 0 END) AS down
                FROM routing_state
                WHERE proto='bgp' AND ts >= now() - (:mins || ' minutes')::interval
                GROUP BY 1
                ORDER BY 2 DESC, 3 DESC
                """
            )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes}).fetchall()
        return {"rows": [{"device": r[0], "up": int(r[1] or 0), "down": int(r[2] or 0)} for r in rows]}

    async def charts_incidents_timeline(window_minutes: int = 60) -> Dict[str, Any]:
        from sqlalchemy import text
        from .db import IncidentModel
        
        # Smart Mocking
        if not has_real_data(IncidentModel):
            from .mock_data import mock_incidents_timeline_data
            return mock_incidents_timeline_data()
            
        if not db_ok:
            return {"rows": []}
        is_sqlite = os.getenv("DATABASE_URL", "sqlite").startswith("sqlite")
        if is_sqlite:
            q = text(
                """
                SELECT site_id, window_start, window_end, severity, confidence
                FROM incidents
                WHERE window_start >= datetime('now', :neg)
                ORDER BY window_start DESC
                LIMIT 200
                """
            )
        else:
            q = text(
                """
                SELECT site_id, window_start, window_end, severity, confidence
                FROM incidents
                WHERE window_start >= now() - (:mins || ' minutes')::interval
                ORDER BY window_start DESC
                LIMIT 200
                """
            )
        mins = -window_minutes
        neg = f"{mins} minutes"
        from .db import get_engine
        with get_engine().connect() as c:
            rows = c.execute(q, {"neg": neg, "mins": window_minutes}).fetchall()
        data = []
        for r in rows:
            data.append({"site": r[0], "start": str(r[1]), "end": str(r[2]), "severity": r[3], "confidence": float(r[4] or 0)})
        return {"rows": data}
        import json
        try:
            smap = json.loads(site_map or "{}")
            if db_ok:
                from datetime import datetime
                # Pull recent data via DB helper JSON
                z = db_recent_zbx(200)
                s = db_recent_sand(200)
                # Convert json records to Pydantic
                z_objs = [ZabbixEvent(**zi) for zi in z]
                s_objs = [SandvineMetric(**{**si, "ts": datetime.fromisoformat(si["ts"])}) for si in s]
            else:
                z_objs = get_recent_zabbix(200)
                s_objs = get_recent_sandvine(200)
            inc = correlate(z_objs, s_objs, smap, window_sec)
            request.session["correlate_preview"] = [
                {
                    "site_id": i.site_id,
                    "window_start": i.window_start.isoformat(),
                    "window_end": i.window_end.isoformat(),
                    "devices": i.devices,
                    "status_summary": i.status_summary,
                    "metrics_summary": i.metrics_summary,
                    "confidence": i.confidence,
                }
                for i in inc
            ]
        except Exception as e:
            request.session["correlate_preview"] = {"error": str(e)}
        return RedirectResponse(url="/ui", status_code=303)

    # --- Proactive Monitoring Charts ---

    @app.get("/charts/anomalies")
    async def chart_anomalies(window_minutes: int = 60) -> Dict[str, Any]:
        """ECharts data for anomaly timeline."""
        from .db import AnomalyEventModel
        
        # Smart Mocking
        if not has_real_data(AnomalyEventModel):
            from .mock_data import mock_anomalies_data
            return mock_anomalies_data(window_minutes)

    @app.get("/charts/device-health")
    async def chart_device_health() -> Dict[str, Any]:
        """Current device health metrics for gauges."""
        from .db import DeviceHealthModel
        
        # Smart Mocking
        if not has_real_data(DeviceHealthModel):
            from .mock_data import mock_device_health_data
            return mock_device_health_data()

    @app.get("/charts/optical-health")
    async def chart_optical_health() -> Dict[str, Any]:
        """Current optical health metrics."""
        from .db import OpticalMetricsModel
        
        # Smart Mocking
        if not has_real_data(OpticalMetricsModel):
            from .mock_data import mock_optical_health_data
            return mock_optical_health_data()



    @app.get("/api/devices")
    async def get_devices(request: Request) -> Dict[str, Any]:
        """Read devices from YAML."""
        # devices.yaml holds plaintext device credentials, so this was returning
        # SSH/Telnet passwords to any anonymous caller.
        require_admin(request)
        cfg_path = os.getenv("DEVICE_CONFIG", os.path.join(os.getcwd(), "data", "devices.yaml"))
        if not os.path.exists(cfg_path):
            return {"devices": []}
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            return {"devices": data.get("devices", [])}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    class DeviceItem(BaseModel):
        hostname: str
        driver: str
        username: str
        password: str
        optional_args: Optional[Dict[str, Any]] = None

    class DevicesPayload(BaseModel):
        devices: List[DeviceItem]

    @app.post("/api/devices")
    async def save_devices(request: Request, payload: DevicesPayload) -> Dict[str, str]:
        """Write devices to YAML."""
        # An anonymous write here meant anyone could repoint the pollers at hosts
        # and credentials of their choosing.
        require_admin(request)
        cfg_path = os.getenv("DEVICE_CONFIG", os.path.join(os.getcwd(), "data", "devices.yaml"))
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
            
            # Convert pydantic models to dict
            data = {"devices": [d.model_dump() for d in payload.devices]}
            
            with open(cfg_path, "w", encoding="utf-8") as f:
                yaml.safe_dump(data, f, default_flow_style=False)
            return {"status": "ok"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/devices", response_class=HTMLResponse)
    async def devices_page(request: Request):
        from fastapi.templating import Jinja2Templates
        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        return templates.TemplateResponse("devices.html", {"request": request, "is_admin": is_admin(request)})

    @app.get("/api/vendor-devices")
    async def get_vendor_devices() -> Dict[str, Any]:
        """Get status of vendor-specific devices (Calix, Cambium)."""
        result = {
            "calix": {"configured": False, "platforms": []},
            "cambium": {"configured": False, "count": 0}
        }
        
        # Check Calix platforms
        from .config import load_calix_cloud_from_env, load_calix_cms_from_env, load_calix_smx_from_env
        
        cloud_cfg = load_calix_cloud_from_env()
        if cloud_cfg.base_url and cloud_cfg.client_id and cloud_cfg.client_secret:
            result["calix"]["configured"] = True
            result["calix"]["platforms"].append({
                "name": "Calix Cloud",
                "type": "cloud",
                "url": cloud_cfg.base_url
            })
        
        cms_cfg = load_calix_cms_from_env()
        if cms_cfg.base_url and cms_cfg.username and cms_cfg.password:
            result["calix"]["configured"] = True
            result["calix"]["platforms"].append({
                "name": "Calix CMS",
                "type": "cms",
                "url": cms_cfg.base_url
            })
        
        smx_cfg = load_calix_smx_from_env()
        if smx_cfg.base_url and smx_cfg.api_token:
            result["calix"]["configured"] = True
            result["calix"]["platforms"].append({
                "name": "Calix SMx",
                "type": "smx",
                "url": smx_cfg.base_url
            })
        
        # Check Cambium
        from .config import load_cambium_from_env
        cambium_cfg = load_cambium_from_env()
        if cambium_cfg.base_url and cambium_cfg.api_token:
            result["cambium"]["configured"] = True
            result["cambium"]["url"] = cambium_cfg.base_url
        
        return result



    return app


app = create_app()
