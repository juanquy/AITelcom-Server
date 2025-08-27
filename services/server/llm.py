import os
from dataclasses import dataclass
from typing import Optional, Any, Dict, List, AsyncGenerator

import httpx


@dataclass
class LLMConfig:
    provider: str = "mock"  # mock | vllm
    base_url: str = "http://vllm:8000"
    model: str = "meta-llama/Llama-3.1-8B-Instruct"
    api_key: Optional[str] = None
    max_tokens: int = 512
    temperature: float = 0.2


class LLMClient:
    def __init__(self, cfg: LLMConfig):
        self.cfg = cfg

    async def chat(self, prompt: str) -> str:
        if self.cfg.provider == "mock":
            return self._mock_reply(prompt)
        elif self.cfg.provider == "vllm":
            return await self._chat_vllm(prompt)
        elif self.cfg.provider == "ollama":
            return await self._chat_openai_compatible(prompt)
        else:
            return self._mock_reply(prompt)

    async def chat_stream(self, prompt: str):
        """Yield chunks of a reply for streaming UIs.

        For providers without streaming, this splits the final reply into sentences.
        """
        try:
            if self.cfg.provider in ("vllm", "ollama"):
                # Attempt OpenAI-compatible streaming
                messages = [{"role": "user", "content": prompt}]
                stream = await self._openai_chat(messages, tools=None, stream=True)  # type: ignore
                async for obj in stream:  # type: ignore
                    # Expect SSE with choices[].delta.content
                    try:
                        choices = obj.get("choices") or []
                        if not choices:
                            continue
                        delta = choices[0].get("delta") or {}
                        content = delta.get("content")
                        if content:
                            yield {"delta": content}
                    except Exception:
                        continue
                return
            # Non-streaming fallback
            text = await self.chat(prompt)
            for chunk in text.split(". "):
                if not chunk:
                    continue
                if not chunk.endswith("."):
                    chunk = chunk + "."
                yield {"delta": chunk + " "}
            yield {"done": True}
        except Exception as e:
            yield {"error": str(e)}

    async def _openai_chat(self, messages: List[Dict[str, Any]], tools: Optional[List[Dict[str, Any]]] = None, stream: bool = False) -> Dict[str, Any] | AsyncGenerator[Dict[str, Any], None]:
        headers = {"Content-Type": "application/json"}
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"
        url = self.cfg.base_url.rstrip("/") + "/v1/chat/completions"
        payload: Dict[str, Any] = {
            "model": self.cfg.model,
            "messages": messages,
            "temperature": self.cfg.temperature,
            "max_tokens": self.cfg.max_tokens,
        }
        if tools:
            payload["tools"] = tools
        if stream:
            payload["stream"] = True
        if stream:
            async def gen():
                async with httpx.AsyncClient(timeout=None) as client:
                    async with client.stream("POST", url, json=payload, headers=headers) as resp:
                        resp.raise_for_status()
                        async for line in resp.aiter_lines():
                            if not line or not line.startswith("data: "):
                                continue
                            data = line[len("data: "):].strip()
                            if data == "[DONE]":
                                yield {"done": True}
                                break
                            try:
                                obj = httpx.Response(200, json=None)
                                # Using httpx JSON parser is not exposed; use stdlib
                                import json as _json
                                obj = _json.loads(data)
                                yield obj
                            except Exception:
                                continue
            return gen()
        else:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                return resp.json()

    async def chat_with_tools(self, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]], stream: bool = False) -> Dict[str, Any]:
        if self.cfg.provider in ("vllm", "ollama"):
            data = await self._openai_chat(messages, tools=tools, stream=False)
            return data
        # Fallback to simple chat
        text = await self.chat("\n".join([m.get("content", "") for m in messages if m.get("role") == "user"]))
        return {"choices": [{"message": {"role": "assistant", "content": text}}]}

    def _mock_reply(self, prompt: str) -> str:
        # Simple, safe offline response for development
        return (
            "[mock] I read your request and will propose steps "
            "with risk, validation, and rollback. Provide 'facts <device>' "
            "or 'intf <device> <interface>' or 'plan <target>'."
        )

    async def _chat_vllm(self, prompt: str) -> str:
        # Minimal vLLM-compatible client using OpenAI API shim
        import time
        start = time.time()
        headers = {}
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"

        payload = {
            "model": self.cfg.model,
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": self.cfg.max_tokens,
            "temperature": self.cfg.temperature,
        }

        url = self.cfg.base_url.rstrip("/") + "/v1/chat/completions"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
        finally:
            try:
                from . import db as _db
                _db.log_llm(self.cfg.provider, self.cfg.model, (time.time()-start)*1000.0)
            except Exception:
                pass

    async def _chat_openai_compatible(self, prompt: str) -> str:
        # Ollama recent versions provide OpenAI-compatible endpoints at /v1
        import time
        start = time.time()
        headers = {}
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"

        payload = {
            "model": self.cfg.model,
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": self.cfg.max_tokens,
            "temperature": self.cfg.temperature,
        }
        url = self.cfg.base_url.rstrip("/") + "/v1/chat/completions"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
        finally:
            try:
                from . import db as _db
                _db.log_llm(self.cfg.provider, self.cfg.model, (time.time()-start)*1000.0)
            except Exception:
                pass
