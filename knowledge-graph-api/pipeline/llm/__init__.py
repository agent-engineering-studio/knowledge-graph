"""LLM provider abstraction for entity/relation extraction.

The extraction stage of the pipeline calls an LLM to convert text chunks
into structured JSON. The provider is pluggable so the same pipeline can
run against a local Ollama model, a hosted Anthropic Claude model, or
future providers without touching the call sites.

Embeddings are NOT covered by this abstraction — they remain wired to
``OLLAMA_EMBEDDING_MODEL`` via ``pipeline.embedder`` because the vector
index is sized to that model's output (768 dims for ``nomic-embed-text``).
"""

from __future__ import annotations

from pipeline.llm.base import LLMProvider
from pipeline.llm.factory import get_llm_provider

__all__ = ["LLMProvider", "get_llm_provider"]
