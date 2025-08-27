from __future__ import annotations

import json
from typing import Any, AsyncGenerator, Dict, List
import os
from sqlalchemy import text


class AgentOrchestrator:
    def __init__(self, llm_client, tools_registry: Dict[str, Any], context_providers: Dict[str, Any] | None = None):
        self.llm = llm_client
        self.tools = tools_registry
        self.ctx = context_providers or {}
        self._ctx_runtime: Dict[str, Any] | None = None

    def build_system_prompt(self) -> str:
        tool_list = []
        for t in self.tools.values():
            tool_list.append(f"- {t.name}: {t.description} Params: {json.dumps(t.parameters)}")
        context = self._build_context_summary()
        return (
            "You are a cautious network operations assistant for a telecom. "
            "Use tools to fetch facts before proposing actions. Never execute changes; only propose plans. "
            "Prefer concise, structured outputs with risks, validation and rollback.\n\n"
            f"Context:\n{context}\n\n"
            "Available tools:\n" + "\n".join(tool_list)
        )

    async def stream_chat(self, user_text: str, meta: Dict[str, Any] | None = None) -> AsyncGenerator[Dict[str, Any], None]:
        self._ctx_runtime = meta or {}
        system = self.build_system_prompt()
        prompt = f"System: {system}\nUser: {user_text}"
        # Lightweight intent routing before LLM call to improve responsiveness
        routed = await self._maybe_route(user_text)
        if routed is not None:
            yield {"event": "tool_result", "result": routed}
            yield {"delta": json.dumps(routed)}
            yield {"done": True}
            self._ctx_runtime = None
            return
        # Otherwise, try function-calling then stream final
        tools = self._openai_tools()
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user_text}]
        data = await self.llm.chat_with_tools(messages, tools, stream=False)
        msg = data.get("choices", [{}])[0].get("message", {})
        tool_calls = msg.get("tool_calls") or []
        if tool_calls:
            call = tool_calls[0]
            try:
                name = call.get("function", {}).get("name")
                args = call.get("function", {}).get("arguments") or "{}"
                params = json.loads(args)
            except Exception as e:
                yield {"event": "error", "error": str(e)}
                self._ctx_runtime = None
                return
            yield {"event": "tool_call", "name": name, "params": params}
            try:
                result = self._execute_tool(name, params)
            except Exception as e:
                result = {"error": str(e)}
            # If approval required, stop here
            if isinstance(result, dict) and result.get("approval_required"):
                yield {"event": "approval_required", **result}
                self._ctx_runtime = None
                return
            yield {"event": "tool_result", "name": name, "result": result}
            messages.append({"role": "assistant", "content": None, "tool_calls": tool_calls})
            messages.append({"role": "tool", "tool_call_id": call.get("id"), "name": name, "content": json.dumps(result)})
            data2 = await self.llm.chat_with_tools(messages, tools, stream=False)
            msg2 = data2.get("choices", [{}])[0].get("message", {})
            final = msg2.get("content") or json.dumps(result)
            for chunk in final.split(". "):
                if chunk:
                    if not chunk.endswith("."):
                        chunk += "."
                    yield {"delta": chunk + " "}
            yield {"done": True}
            self._ctx_runtime = None
        else:
            async for ev in self.llm.chat_stream(prompt):
                yield ev
            self._ctx_runtime = None

    async def chat(self, user_text: str, meta: Dict[str, Any] | None = None) -> Dict[str, Any]:
        self._ctx_runtime = meta or {}
        system = self.build_system_prompt()
        prompt = f"System: {system}\nUser: {user_text}"
        routed = await self._maybe_route(user_text)
        if routed is not None:
            self._ctx_runtime = None
            return {"reply": json.dumps(routed)}
        # Function-calling attempt: prepare tools
        tools = self._openai_tools()
        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": user_text},
        ]
        data = await self.llm.chat_with_tools(messages, tools, stream=False)
        msg = data.get("choices", [{}])[0].get("message", {})
        tool_calls = msg.get("tool_calls") or []
        if tool_calls:
            # Execute the first tool call
            call = tool_calls[0]
            try:
                name = call.get("function", {}).get("name")
                args = call.get("function", {}).get("arguments") or "{}"
                params = json.loads(args)
                result = self._execute_tool(name, params)
            except Exception as e:
                result = {"error": str(e)}
            # Second call with tool result
            messages.append({"role": "assistant", "content": None, "tool_calls": tool_calls})
            messages.append({"role": "tool", "tool_call_id": call.get("id"), "name": name, "content": json.dumps(result)})
            data2 = await self.llm.chat_with_tools(messages, tools, stream=False)
            msg2 = data2.get("choices", [{}])[0].get("message", {})
            final = msg2.get("content") or json.dumps(result)
            self._ctx_runtime = None
            return {"reply": final}
        else:
            final = msg.get("content") if msg else None
            if not final:
                final = await self.llm.chat(prompt)
            self._ctx_runtime = None
            return {"reply": final}

    async def _maybe_route(self, user_text: str) -> Dict[str, Any] | None:
        text = (user_text or "").strip().lower()
        try:
            if text.startswith("facts "):
                device = text.split(" ", 1)[1]
                out = self.tools["read_device_facts"].handler(device=device)
                return {"facts": out}
            if text.startswith("intf "):
                parts = text.split()
                if len(parts) >= 3:
                    out = self.tools["check_interface_status"].handler(device=parts[1], interface=parts[2])
                    return {"interface": out}
            if text.startswith("flows"):
                # flows site-nyc 60
                parts = text.split()
                site = parts[1] if len(parts) > 1 else None
                mins = int(parts[2]) if len(parts) > 2 else 60
                out = self.tools["top_flows"].handler(site=site, window_minutes=mins)
                return {"flows": out}
            if text.startswith("plan "):
                target = text.split(" ", 1)[1]
                out = self.tools["propose_change_plan"].handler(target=target, dry_run=True)
                return {"plan": out}
        except Exception as e:
            return {"error": str(e)}
        return None

    def _openai_tools(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for t in self.tools.values():
            out.append({
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                }
            })
        return out

    def _execute_tool(self, name: str, params: Dict[str, Any]) -> Any:
        tool = self.tools.get(name)
        if not tool:
            raise ValueError(f"unknown tool {name}")
        if tool.permission == "act":
            # For now, do not execute act tools; require approval integration
            try:
                from ..db import create_pending_action
                # We don't have request context here; user_id resolved at API
                action_id = create_pending_action(user_id=None, tool=name, params=params)
            except Exception:
                action_id = -1
            return {"approval_required": True, "tool": name, "params": params, "action_id": action_id}
        return tool.handler(**params)

    def _build_context_summary(self) -> str:
        try:
            # Summarize alarms (last 60m) and top traffic
            is_sqlite = os.getenv("DATABASE_URL", "").startswith("sqlite")
            eng = __import__(__name__.rsplit(".",1)[0] + ".db", fromlist=["get_engine"]).db.get_engine()  # type: ignore
            with eng.connect() as c:
                site_filter = ""
                if self._ctx_runtime and self._ctx_runtime.get("site"):
                    site = self._ctx_runtime.get("site")
                    # When site is provided, approximate filter using device mapping not yet available; keep generic
                q_alarms = text(
                    "SELECT severity, COUNT(*) FROM zabbix_events WHERE ts >= {} GROUP BY severity".format(
                        "datetime('now','-60 minutes')" if is_sqlite else "now() - interval '60 minutes'"
                    )
                )
                rows = c.execute(q_alarms).fetchall()
                alarms = ", ".join([f"{r[0]}:{r[1]}" for r in rows]) or "none"
                q_lat = text(
                    "SELECT AVG(latency_ms) FROM sandvine_metrics WHERE ts >= {} AND latency_ms IS NOT NULL".format(
                        "datetime('now','-60 minutes')" if is_sqlite else "now() - interval '60 minutes'"
                    )
                )
                lat = float(c.execute(q_lat).scalar() or 0)
                return f"Alarms(last60m): {alarms}; Avg latency(last60m): {round(lat,1)} ms."
        except Exception:
            return "No context available"
