import os
from typing import Optional, Dict, Any

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

from .llm import LLMClient, LLMConfig
from .tools.network import NetworkTools
from .tools.rag import RAGTools
from .integrations.zabbix import ZabbixEvent
from .integrations.sandvine import SandvineMetric
from .correlation import correlate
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
from fastapi import Request, Form
from starlette.middleware.sessions import SessionMiddleware
from .metrics import (
    prometheus_middleware,
    metrics_endpoint,
    webhook_events_total,
    correlation_incidents_total,
    correlation_duration_seconds,
)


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


def create_app() -> FastAPI:
    app = FastAPI(title="Telcom AI Server", version="0.1.0")
    cookie_secret = os.getenv("UI_COOKIE_SECRET", os.getenv("ADMIN_UI_TOKEN", "changeme-please"))
    app.add_middleware(SessionMiddleware, secret_key=cookie_secret)
    app.middleware("http")(prometheus_middleware)

    # LLM configuration from environment (defaults to mock/offline)
    llm_cfg = LLMConfig(
        provider=os.getenv("LLM_PROVIDER", "mock"),
        base_url=os.getenv("LLM_BASE_URL", "http://vllm:8000"),
        model=os.getenv("LLM_MODEL", "meta-llama/Llama-3.1-8B-Instruct"),
        api_key=os.getenv("LLM_API_KEY"),
        max_tokens=int(os.getenv("LLM_MAX_TOKENS", "512")),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.2")),
    )

    llm = LLMClient(llm_cfg)
    net_tools = NetworkTools()
    rag_tools = RAGTools()
    settings = load_settings()

    # Initialize database (SQLite by default)
    try:
        from .db import init_db, save_zabbix_events as db_save_zbx, save_sandvine_metrics as db_save_sand, recent_zabbix as db_recent_zbx, recent_sandvine as db_recent_sand
        init_db()
        db_ok = True
    except Exception:
        db_ok = False

    @app.get("/healthz")
    def healthz() -> Dict[str, str]:
        return {"status": "ok"}

    @app.get("/metrics")
    async def metrics():
        return await metrics_endpoint()

    @app.post("/chat")
    async def chat(req: ChatRequest) -> Dict[str, Any]:
        system = (
            "You are a cautious network operations assistant for a telecom. "
            "Never make changes without explicit approval. Prefer dry-run and "
            "clearly list risks, validation steps, and rollback."
        )

        tools = [
            net_tools.read_device_facts,
            net_tools.check_interface_status,
            net_tools.propose_change_plan,
        ]

        # Simple tool-use shim: if the prompt matches a known intent, run a tool.
        text = req.input.strip().lower()
        if text.startswith("facts "):
            device = text.split(" ", 1)[1]
            return {"reply": net_tools.read_device_facts(device=device)}
        if text.startswith("intf "):
            parts = text.split()
            if len(parts) < 3:
                raise HTTPException(status_code=400, detail="Usage: intf <device> <interface>")
            return {
                "reply": net_tools.check_interface_status(device=parts[1], interface=parts[2])
            }
        if text.startswith("plan "):
            # example: plan deviceX "shut/no shut Gi0/1"
            payload = text.split(" ", 1)[1]
            return {
                "reply": net_tools.propose_change_plan(target=payload, dry_run=True)
            }

        # Otherwise, call the LLM backend
        prompt = f"System: {system}\nUser: {req.input}"
        reply = await llm.chat(prompt)
        return {"reply": reply}

    @app.post("/actions/plan")
    async def plan(req: PlanRequest) -> Dict[str, Any]:
        plan = net_tools.propose_change_plan(
            target=req.intent, context=req.context or {}, dry_run=req.dry_run
        )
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
        if secret and x_token != secret:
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

    # --- Minimal Web UI for settings ---
    @app.get("/ui", response_class=HTMLResponse)
    async def ui(request: Request) -> HTMLResponse:
        from fastapi.templating import Jinja2Templates

        templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))
        return templates.TemplateResponse(
            "ui.html",
            {
                "request": request,
                "settings": settings,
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
        sandvine_token: str = Form(""),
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
    ) -> RedirectResponse:
        # Verify admin token
        if (settings.admin_ui_token or os.getenv("ADMIN_UI_TOKEN")) and admin_token not in (
            settings.admin_ui_token,
            os.getenv("ADMIN_UI_TOKEN"),
        ):
            raise HTTPException(status_code=401, detail="Invalid admin token")
        settings.zabbix_token = zabbix_token
        settings.sandvine_token = sandvine_token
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
        save_settings(settings)
        return RedirectResponse(url="/ui", status_code=303)

    @app.post("/ui/test/zabbix")
    async def ui_test_zabbix(request: Request, admin_token: str = Form(""), payload: str = Form("")) -> RedirectResponse:
        if (settings.admin_ui_token or os.getenv("ADMIN_UI_TOKEN")) and admin_token not in (
            settings.admin_ui_token,
            os.getenv("ADMIN_UI_TOKEN"),
        ):
            raise HTTPException(status_code=401, detail="Invalid admin token")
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
        if (settings.admin_ui_token or os.getenv("ADMIN_UI_TOKEN")) and admin_token not in (
            settings.admin_ui_token,
            os.getenv("ADMIN_UI_TOKEN"),
        ):
            raise HTTPException(status_code=401, detail="Invalid admin token")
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
        if (settings.admin_ui_token or os.getenv("ADMIN_UI_TOKEN")) and admin_token not in (
            settings.admin_ui_token,
            os.getenv("ADMIN_UI_TOKEN"),
        ):
            raise HTTPException(status_code=401, detail="Invalid admin token")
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

    return app


app = create_app()
