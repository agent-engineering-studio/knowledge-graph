"""Ollama-backed LLM provider (legacy default)."""

from __future__ import annotations

import httpx

from config.settings import settings
from pipeline.llm.base import LLMProvider


class OllamaProvider(LLMProvider):
    """Calls the Ollama chat endpoint with ``format:"json"`` for structured output."""

    def __init__(self, *, base_url: str | None = None, model: str | None = None) -> None:
        self._base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self._model = model or settings.OLLAMA_EXTRACTION_MODEL or settings.OLLAMA_LLM_MODEL

    async def chat_json(self, system: str, user: str) -> str:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self._base_url}/api/chat",
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "stream": False,
                    "format": "json",
                },
            )
            response.raise_for_status()
            return response.json()["message"]["content"]
