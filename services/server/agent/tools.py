from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional
from ..tools.zabbix import ZabbixTool


@dataclass
class Tool:
    name: str
    description: str
    parameters: Dict[str, Any]
    handler: Callable[..., Any]
    permission: str = "read"  # read | act


def build_registry(deps: Dict[str, Any]) -> Dict[str, Tool]:
    """Create the tool registry using injected dependencies (DB accessors, helpers)."""
    net_tools = deps["net_tools"]
    db = deps["db"]
    zabbix = ZabbixTool()

    def t_zabbix_active_problems() -> Any:
        return zabbix.get_active_problems()

    def t_zabbix_host_problems(host: str) -> Any:
        return zabbix.get_host_problems(host)

    def t_zabbix_check_item(host: str, key: str) -> Any:
        return zabbix.check_item(host, key)

    def t_read_device_facts(device: str) -> Any:
        return net_tools.read_device_facts(device=device)

    def t_check_interface_status(device: str, interface: str) -> Any:
        return net_tools.check_interface_status(device=device, interface=interface)

    def t_propose_change_plan(target: str, dry_run: bool = True, context: Optional[Dict[str, Any]] = None) -> Any:
        out = net_tools.propose_change_plan(target=target, dry_run=dry_run, context=context or {})
        if isinstance(out, dict):
            # Ensure structured fields
            out.setdefault("target", target)
            out.setdefault("risks", ["Change may impact traffic", "Rollback may be required"])
            out.setdefault("validation", ["Check interface status", "Verify alarms are cleared"])
            out.setdefault("rollback", ["Revert interface state", "Notify stakeholders"])
            out.setdefault("steps", out.get("steps", ["Prepare change", "Apply change", "Validate"]))
            return out
        # Wrap string into structured plan
        return {
            "target": target,
            "summary": str(out),
            "steps": ["Prepare", "Apply", "Validate"],
            "risks": ["Potential traffic disruption"],
            "validation": ["Check alarms/latency"],
            "rollback": ["Revert configuration"],
        }

    def t_site_overview(site: Optional[str] = None, window_minutes: int = 60) -> Any:
        # Aggregate simple metrics from DB
        from sqlalchemy import text
        eng = db["engine"]()
        is_sqlite = db["is_sqlite"]()
        with eng.connect() as c:
            # traffic aggregate
            q_traffic = text(
                "SELECT SUM(traffic_bps) FROM sandvine_metrics WHERE ts >= {}".format(
                    "datetime('now', :neg)" if is_sqlite else "now() - (:mins || ' minutes')::interval"
                )
            )
            traffic = float(c.execute(q_traffic, {"neg": f"-{window_minutes} minutes", "mins": window_minutes}).scalar() or 0)
            # alarms counts
            q_alarms = text(
                "SELECT severity, COUNT(*) FROM zabbix_events WHERE ts >= {} GROUP BY severity".format(
                    "datetime('now', :neg)" if is_sqlite else "now() - (:mins || ' minutes')::interval"
                )
            )
            rows = c.execute(q_alarms, {"neg": f"-{window_minutes} minutes", "mins": window_minutes}).fetchall()
            alarms = {str(r[0]): int(r[1]) for r in rows}
        return {"traffic_bps": traffic, "alarms": alarms, "window_minutes": window_minutes}

    def t_top_flows(site: Optional[str] = None, window_minutes: int = 60, limit: int = 10, group_by: str = "category") -> Any:
        from sqlalchemy import text
        eng = db["engine"]()
        is_sqlite = db["is_sqlite"]()
        base = "FROM flow_summary WHERE ts >= {}".format(
            "datetime('now', :neg)" if is_sqlite else "now() - (:mins || ' minutes')::interval"
        )
        params = {"neg": f"-{window_minutes} minutes", "mins": window_minutes, "limit": limit}
        if site:
            base += " AND site_id = :site"
            params["site"] = site
        if group_by == "app":
            sel = "SELECT app, SUM(bytes) AS bytes " + base + " GROUP BY app ORDER BY bytes DESC LIMIT :limit"
        else:
            # category grouping done on the fly
            sel = "SELECT app, SUM(bytes) AS bytes " + base + " GROUP BY app ORDER BY bytes DESC LIMIT :limit"
        q = text(sel)
        rows = []
        with eng.connect() as c:
            rows = c.execute(q, params).fetchall()
        if group_by == "app":
            return {"rows": [{"app": r[0], "bytes": float(r[1] or 0)} for r in rows]}
        else:
            from ..utils.app_categorizer import app_to_category
            agg: Dict[str, float] = {}
            for r in rows:
                cat = app_to_category(str(r[0]))
                agg[cat] = agg.get(cat, 0.0) + float(r[1] or 0)
            top = sorted(agg.items(), key=lambda x: x[1], reverse=True)[:limit]
            return {"rows": [{"category": k, "bytes": v} for k, v in top]}

    # Act tool: apply_change (simulated)
    def x_apply_change(target: str, dry_run: bool = False, plan: Optional[str] = None) -> Any:
        # This handler is meant to be run only after approval by the server, not directly by the agent loop.
        steps = []
        steps.append({"step": "precheck", "ok": True, "detail": f"Validated connectivity and backups for {target}"})
        if dry_run:
            steps.append({"step": "dry_run", "ok": True, "detail": f"Simulated applying change to {target}"})
        else:
            steps.append({"step": "apply", "ok": True, "detail": f"Applied planned change to {target}"})
        steps.append({"step": "validate", "ok": True, "detail": f"Post-change validation ok for {target}"})
        return {"ok": True, "target": target, "plan": plan, "steps": steps}

    return {
        "read_device_facts": Tool(
            name="read_device_facts",
            description="Read device facts for a given device name or IP",
            parameters={"type": "object", "properties": {"device": {"type": "string"}}, "required": ["device"]},
            handler=t_read_device_facts,
            permission="read",
        ),
        "check_interface_status": Tool(
            name="check_interface_status",
            description="Check interface status on a device",
            parameters={
                "type": "object",
                "properties": {"device": {"type": "string"}, "interface": {"type": "string"}},
                "required": ["device", "interface"],
            },
            handler=t_check_interface_status,
            permission="read",
        ),
        "site_overview": Tool(
            name="site_overview",
            description="Summarize alarms and traffic for recent window",
            parameters={
                "type": "object",
                "properties": {"site": {"type": "string"}, "window_minutes": {"type": "integer", "default": 60}},
            },
            handler=t_site_overview,
            permission="read",
        ),
        "top_flows": Tool(
            name="top_flows",
            description="Top flows by app or category for a site and window",
            parameters={
                "type": "object",
                "properties": {
                    "site": {"type": "string"},
                    "window_minutes": {"type": "integer", "default": 60},
                    "limit": {"type": "integer", "default": 10},
                    "group_by": {"type": "string", "enum": ["app", "category"], "default": "category"},
                },
            },
            handler=t_top_flows,
            permission="read",
        ),
        "propose_change_plan": Tool(
            name="propose_change_plan",
            description="Propose a change plan (plan-only, no execution)",
            parameters={"type": "object", "properties": {"target": {"type": "string"}}, "required": ["target"]},
            handler=t_propose_change_plan,
            permission="read",
        ),
        "apply_change": Tool(
            name="apply_change",
            description="Apply a previously reviewed change to the network (requires approval)",
            parameters={
                "type": "object",
                "properties": {"target": {"type": "string"}, "dry_run": {"type": "boolean", "default": False}, "plan": {"type": "string"}},
                "required": ["target"],
            },
            handler=x_apply_change,
            permission="act",
        ),
        "zabbix_active_problems": Tool(
            name="zabbix_active_problems",
            description="Get active Zabbix problems (severity >= Average)",
            parameters={"type": "object", "properties": {}},
            handler=t_zabbix_active_problems,
            permission="read",
        ),
        "zabbix_host_problems": Tool(
            name="zabbix_host_problems",
            description="Get problems for a specific host",
            parameters={"type": "object", "properties": {"host": {"type": "string"}}, "required": ["host"]},
            handler=t_zabbix_host_problems,
            permission="read",
        ),
        "zabbix_check_item": Tool(
            name="zabbix_check_item",
            description="Check last value of a Zabbix item key on a host",
            parameters={"type": "object", "properties": {"host": {"type": "string"}, "key": {"type": "string"}}, "required": ["host", "key"]},
            handler=t_zabbix_check_item,
            permission="read",
        ),
        "zabbix_check_history": Tool(
            name="zabbix_check_history",
            description="Get recent history for Zabbix items",
            parameters={"type": "object", "properties": {"item_ids": {"type": "array", "items": {"type": "string"}}}, "required": ["item_ids"]},
            handler=lambda item_ids: zabbix.check_history(item_ids),
            permission="read",
        ),
    }
