"""llama.cpp-backed LLM provider (self-hosted inference server, default)."""

from __future__ import annotations

import httpx

from config.settings import settings
from pipeline.llm.base import LLMProvider


class LlamaCppProvider(LLMProvider):
    """Calls llama.cpp's OpenAI-compatible chat endpoint.

    ``response_format: json_object`` is not a polite request here: llama.cpp
    implements it by constraining sampling with a JSON grammar, so the output
    is well-formed by construction rather than by the model's good behaviour.
    That matters for the extraction stage, whose caller does a bare
    ``json.loads`` on whatever comes back.
    """

    def __init__(self, *, base_url: str | None = None, model: str | None = None) -> None:
        self._base_url = (base_url or settings.LLAMACPP_BASE_URL).rstrip("/")
        self._model = (
            model or settings.LLAMACPP_EXTRACTION_MODEL or settings.LLAMACPP_LLM_MODEL
        )
        self._api_key = settings.LLAMACPP_API_KEY
        self._timeout = settings.LLAMACPP_TIMEOUT_SECONDS

    async def chat_json(self, system: str, user: str) -> str:
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else None
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                f"{self._base_url}/v1/chat/completions",
                headers=headers,
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "stream": False,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                },
            )
            response.raise_for_status()
            data = response.json()
            try:
                return str(data["choices"][0]["message"]["content"])
            except (KeyError, IndexError, TypeError) as exc:
                raise RuntimeError(
                    f"unexpected llama.cpp response shape: {exc}"
                ) from exc
