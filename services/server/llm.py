import os
from dataclasses import dataclass
from typing import Optional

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

    def _mock_reply(self, prompt: str) -> str:
        # Simple, safe offline response for development
        return (
            "[mock] I read your request and will propose steps "
            "with risk, validation, and rollback. Provide 'facts <device>' "
            "or 'intf <device> <interface>' or 'plan <target>'."
        )

    async def _chat_vllm(self, prompt: str) -> str:
        # Minimal vLLM-compatible client using OpenAI API shim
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
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    async def _chat_openai_compatible(self, prompt: str) -> str:
        # Ollama recent versions provide OpenAI-compatible endpoints at /v1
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
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()
