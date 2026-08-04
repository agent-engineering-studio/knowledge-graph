"""LLM provider abstraction for entity/relation extraction.

The extraction stage of the pipeline calls an LLM to convert text chunks
into structured JSON. The provider is pluggable so the same pipeline can
run against the self-hosted llama.cpp server (the default), a local Ollama
model, or a hosted Anthropic Claude model, without touching the call sites.

Embeddings are NOT covered by this abstraction: they are selected on their
own by ``EMBEDDING_PROVIDER`` in ``pipeline.embedder``. The split is
deliberate — extraction can be swapped freely, embeddings cannot, because
the Redis index is sized to the model's output width (1024 for
``Qwen3-Embedding-0.6B``, 768 for ``nomic-embed-text``) and changing it
means rebuilding the index and re-ingesting every document.
"""

from __future__ import annotations

from pipeline.llm.base import LLMProvider
from pipeline.llm.factory import get_llm_provider

__all__ = ["LLMProvider", "get_llm_provider"]
