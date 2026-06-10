"""Anthropic Claude provider for extraction-time JSON output.

Uses the ``anthropic`` Python SDK directly (no MAF dependency) to keep
this package lightweight. Targets Haiku by default for cost: extraction
is a high-volume, narrow-schema task — Haiku 4.5 is the right tool.

The provider forces JSON output by appending a brief reinforcement to
the system prompt and stripping any code fences from the response.
"""

from __future__ import annotations

from anthropic import AsyncAnthropic

from config.settings import settings
from pipeline.llm.base import LLMProvider

_JSON_REINFORCEMENT = (
    "\n\nIMPORTANT: respond with raw JSON only. No prose, no code fences, "
    "no preamble — just the JSON object starting with { and ending with }."
)


def _strip_code_fences(text: str) -> str:
    """Remove ```json … ``` wrappers that Claude sometimes emits anyway."""

    stripped = text.strip()
    if stripped.startswith("```"):
        # drop the opening fence (with or without language tag)
        first_newline = stripped.find("\n")
        if first_newline != -1:
            stripped = stripped[first_newline + 1 :]
        # drop the closing fence
        if stripped.rstrip().endswith("```"):
            stripped = stripped.rstrip()[:-3]
    return stripped.strip()


class AnthropicProvider(LLMProvider):
    """Calls Claude via the Anthropic Messages API and returns raw JSON text."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
    ) -> None:
        resolved_key = api_key or settings.ANTHROPIC_API_KEY
        if not resolved_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is required when KG_LLM_PROVIDER=anthropic"
            )
        self._client = AsyncAnthropic(api_key=resolved_key)
        self._model = model or settings.ANTHROPIC_EXTRACTION_MODEL
        self._max_tokens = max_tokens

    async def chat_json(self, system: str, user: str) -> str:
        response = await self._client.messages.create(
            model=self._model,
            max_tokens=self._max_tokens,
            system=system + _JSON_REINFORCEMENT,
            messages=[{"role": "user", "content": user}],
        )
        # The Anthropic SDK returns a list of content blocks; for plain
        # text completions there is exactly one TextBlock.
        parts: list[str] = []
        for block in response.content:
            text = getattr(block, "text", None)
            if isinstance(text, str):
                parts.append(text)
        return _strip_code_fences("".join(parts))
