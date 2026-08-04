"""Factory that resolves the configured ``LLMProvider``."""

from __future__ import annotations

from config.settings import settings
from pipeline.llm.anthropic_provider import AnthropicProvider
from pipeline.llm.base import LLMProvider
from pipeline.llm.llamacpp_provider import LlamaCppProvider
from pipeline.llm.ollama_provider import OllamaProvider


def get_llm_provider() -> LLMProvider:
    """Return the provider selected by ``KG_LLM_PROVIDER`` (default: llamacpp)."""

    choice = settings.KG_LLM_PROVIDER.lower().strip()
    if choice == "llamacpp":
        return LlamaCppProvider()
    if choice == "anthropic":
        return AnthropicProvider()
    if choice == "ollama":
        return OllamaProvider()
    raise ValueError(
        f"Unknown KG_LLM_PROVIDER={settings.KG_LLM_PROVIDER!r} "
        "(supported: 'llamacpp', 'ollama', 'anthropic')"
    )
