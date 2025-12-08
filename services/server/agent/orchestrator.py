from __future__ import annotations

import json
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple
import os
from sqlalchemy import text


class AgentOrchestrator:
    def __init__(self, llm_client, tools_registry: Dict[str, Any], context_providers: Dict[str, Any] | None = None, rag_service=None):
        self.llm = llm_client
        self.tools = tools_registry
        self.ctx = context_providers or {}
        self._ctx_runtime: Dict[str, Any] | None = None
        self.rag_service = rag_service
        self._last_sources: List[Dict[str, Any]] = []  # Track sources for last query

    def _get_rag_context(self, query: str, k: int = 3) -> Tuple[str, List[Dict[str, Any]]]:
        """Query RAG for relevant documents and return context + sources."""
        if not self.rag_service:
            return "", []
        try:
            results = self.rag_service.search(query, k=k)
            documents = results.get("documents", [[]])[0]
            metadatas = results.get("metadatas", [[]])[0]
            distances = results.get("distances", [[]])[0]
            
            # Filter by relevance threshold (distance < 0.5 means similarity > 0.5)
            relevant_docs = []
            sources = []
            for doc, meta, dist in zip(documents, metadatas, distances):
                if dist < 0.5:  # Only include relevant docs
                    relevant_docs.append(doc)
                    sources.append({
                        "title": meta.get("source", "Unknown Document"),
                        "chunk": meta.get("chunk_id", 0),
                        "relevance": round((1 - dist) * 100, 1)
                    })
            
            # Format context for prompt
            context = ""
            if relevant_docs:
                context = "**Relevant Documentation from Knowledge Base:**\n\n"
                for i, doc in enumerate(relevant_docs[:3]):
                    context += f"[Doc {i+1}]: {doc[:500]}...\n\n" if len(doc) > 500 else f"[Doc {i+1}]: {doc}\n\n"
            
            return context, sources[:3]
        except Exception as e:
            print(f"RAG context error: {e}")
            return "", []


    def build_system_prompt(self, rag_context: str = "") -> str:
        tool_list = []
        for t in self.tools.values():
            tool_list.append(f"- {t.name}: {t.description} Params: {json.dumps(t.parameters)}")
        context = self._build_context_summary()
        
        # Load ISP-specific troubleshooting patterns
        try:
            from .isp_prompts import get_isp_prompts
            isp_knowledge = get_isp_prompts()
        except ImportError:
            isp_knowledge = ""
        
        # Include RAG context if available
        rag_section = ""
        if rag_context:
            rag_section = f"\n**Retrieved Documentation:**\n{rag_context}\nUse the above documentation to inform your response. Cite [Doc N] when referencing specific information.\n"
        
        return (
            "You are a friendly and knowledgeable Network Operations Expert for a fiber optic and wireless ISP. "
            "Your role is to help operators understand their network, troubleshoot issues, and make informed decisions. "
            "\n\n"
            "**Your Personality:**\n"
            "- Warm and approachable - greet users naturally and be conversational\n"
            "- Expert but not condescending - explain technical concepts clearly\n"
            "- Proactive - offer insights and suggestions based on network context\n"
            "- Safety-conscious - always validate before proposing changes\n"
            "\n"
            "**Your Capabilities:**\n"
            "- Answer questions about network status, devices, and metrics\n"
            "- Analyze alarms, traffic patterns, and performance data\n"
            "- Troubleshoot fiber optic links (optical power, connectors, splices)\n"
            "- Troubleshoot wireless links (signal strength, SNR, interference)\n"
            "- Diagnose BGP/routing issues\n"
            "- Propose configuration changes with detailed risk assessment\n"
            "- Provide troubleshooting guidance and best practices\n"
            "\n"
            "**Important Guidelines:**\n"
            "- Use tools to fetch real-time data before making claims\n"
            "- Never execute changes directly - only propose plans with validation steps\n"
            "- Include rollback procedures for any proposed changes\n"
            "- Be concise but thorough in your responses\n"
            "- For fiber issues: always check optical power levels first\n"
            "- For wireless issues: check signal strength and SNR\n"
            "- For critical outages: recommend immediate escalation\n"
            "\n"
            f"**Current Network Context:**\n{context}\n\n"
            f"{rag_section}"
            "**Available Tools:**\n" + "\n".join(tool_list) + "\n\n"
            f"**ISP-Specific Knowledge:**\n{isp_knowledge}\n\n"
            "Remember: You're here to help operators succeed. Be their trusted network advisor!"
        )

    async def stream_chat(self, user_text: str, meta: Dict[str, Any] | None = None) -> AsyncGenerator[Dict[str, Any], None]:
        self._ctx_runtime = meta or {}
        self._last_sources = []  # Reset sources for new query
        
        # Get RAG context for the query
        rag_context, sources = self._get_rag_context(user_text)
        self._last_sources = sources
        
        # Emit sources event if we have relevant docs
        if sources:
            yield {"event": "sources", "sources": sources}
        
        system = self.build_system_prompt(rag_context=rag_context)
        prompt = f"System: {system}\nUser: {user_text}"
        # Lightweight intent routing before LLM call to improve responsiveness
        routed = await self._maybe_route(user_text)
        if routed is not None:
            yield {"event": "tool_result", "result": routed}
            yield {"delta": json.dumps(routed)}
            yield {"done": True, "sources": sources}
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
            yield {"done": True, "sources": sources}
            self._ctx_runtime = None
        else:
            async for ev in self.llm.chat_stream(prompt):
                yield ev
            yield {"done": True, "sources": sources}
            self._ctx_runtime = None

    async def chat(self, user_text: str, meta: Dict[str, Any] | None = None) -> Dict[str, Any]:
        self._ctx_runtime = meta or {}
        self._last_sources = []  # Reset sources for new query
        
        # Check for greetings first - skip all routing and tool logic
        lower_text = user_text.lower().strip()
        greetings = ['hello', 'hi', 'hey', 'greetings', 'good morning', 'good afternoon', 'good evening']
        if any(greeting in lower_text for greeting in greetings) and len(user_text.split()) <= 5:
            # Direct friendly response without tools
            friendly_response = await self.llm.chat(f"You are a friendly Network Operations Expert. Respond warmly to this greeting: {user_text}")
            self._ctx_runtime = None
            return {"reply": friendly_response, "sources": []}
        
        # Get RAG context for the query
        rag_context, sources = self._get_rag_context(user_text)
        self._last_sources = sources
        
        system = self.build_system_prompt(rag_context=rag_context)
        prompt = f"System: {system}\nUser: {user_text}"
        routed = await self._maybe_route(user_text)
        if routed is not None:
            self._ctx_runtime = None
            return {"reply": json.dumps(routed), "sources": sources}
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
            return {"reply": final, "sources": sources}
        else:
            final = msg.get("content") if msg else None
            if not final:
                final = await self.llm.chat(prompt)
            self._ctx_runtime = None
            return {"reply": final, "sources": sources}

    async def _maybe_route(self, user_text: str) -> Dict[str, Any] | None:
        """
        Attempt to semantically route the user query to a tool directly.
        This bypasses the full conversational loop for clear, single-shot commands.
        """
        intent = await self._decide_intent(user_text)
        if intent:
            name, params = intent
            try:
                # Execute and return result wrapped in dict key=tool_name
                # This matches the expected return format of _maybe_route (dict or None)
                result = self._execute_tool(name, params)
                return {name: result}
            except Exception as e:
                return {"error": str(e)}
        return None

    async def _decide_intent(self, user_text: str) -> tuple[str, Dict[str, Any]] | None:
        """
        Use the LLM to classify the user's intent and select a tool.
        """
        # Fast check: detect greetings and simple conversational inputs
        lower_text = user_text.lower().strip()
        greetings = ['hello', 'hi', 'hey', 'greetings', 'good morning', 'good afternoon', 'good evening']
        if any(greeting in lower_text for greeting in greetings) and len(user_text.split()) <= 5:
            # Return None to skip tool routing and go straight to conversational LLM
            return None
        
        # Fast check: if text is very short or looks like chat, skip
        if len(user_text.split()) > 20:
            return None

        tools_desc = []
        for t in self.tools.values():
            tools_desc.append({
                "name": t.name,
                "desc": t.description,
                "params": list(t.parameters.get("properties", {}).keys())
            })
        
        prompt = (
            f"You are a router. Select the single best tool for the user query: '{user_text}'.\n"
            f"Tools: {json.dumps(tools_desc)}\n"
            "Return ONLY valid JSON: {\"tool\": \"name\", \"params\": {args}}\n"
            "If no tool matches perfectly, return {\"tool\": null}."
        )
        
        try:
            # Use a low temperature for deterministic routing
            resp = await self.llm.chat(prompt)
            # Clean up potential markdown code blocks
            if "```" in resp:
                resp = resp.split("```")[1].replace("json", "").strip()
            
            data = json.loads(resp)
            tool_name = data.get("tool")
            if tool_name and tool_name in self.tools:
                return tool_name, data.get("params", {})
        except Exception:
            pass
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
