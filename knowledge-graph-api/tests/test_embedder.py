"""Tests for pipeline.embedder.Embedder."""

import pytest

from config.settings import settings
from pipeline.embedder import Embedder


@pytest.fixture
def ollama_embeddings(monkeypatch, mock_ollama_client):
    """Force the legacy Ollama embedding path (the default is llama.cpp)."""
    monkeypatch.setattr(settings, "EMBEDDING_PROVIDER", "ollama")
    return mock_ollama_client


# ── Ollama (legacy path) ─────────────────────────────────────────────


@pytest.mark.asyncio
async def test_embed_single_ollama(ollama_embeddings) -> None:
    """Embedder should return a 768-D vector for a single text."""
    embedder = Embedder()
    vectors = await embedder.embed(["Hello world"])
    assert len(vectors) == 1
    assert len(vectors[0]) == 768


@pytest.mark.asyncio
async def test_embed_batch_ollama(ollama_embeddings) -> None:
    """Embedder should return one vector per input text."""
    embedder = Embedder()
    texts = ["First sentence.", "Second sentence.", "Third sentence."]
    vectors = await embedder.embed(texts)
    assert len(vectors) == len(texts)
    # The legacy path is one round-trip per text.
    assert ollama_embeddings.post.await_count == len(texts)


# ── llama.cpp (default) ──────────────────────────────────────────────


@pytest.mark.asyncio
async def test_embed_single_llamacpp(mock_llamacpp_client) -> None:
    """Default provider yields the 1024-D Qwen3-Embedding vector."""
    embedder = Embedder()
    vectors = await embedder.embed(["Hello world"])
    assert len(vectors) == 1
    assert len(vectors[0]) == 1024


@pytest.mark.asyncio
async def test_embed_batch_llamacpp_is_a_single_request(mock_llamacpp_client) -> None:
    """The whole batch goes out in ONE request, not one per text."""
    embedder = Embedder()
    texts = ["First.", "Second.", "Third.", "Fourth."]
    vectors = await embedder.embed(texts)

    assert len(vectors) == len(texts)
    assert mock_llamacpp_client.post.await_count == 1

    call = mock_llamacpp_client.post.await_args
    assert call.args[0].endswith("/v1/embeddings")
    assert call.kwargs["json"]["input"] == texts


@pytest.mark.asyncio
async def test_embed_batch_llamacpp_respects_index_order(mock_llamacpp_client) -> None:
    """Vectors must be reordered by ``index``, not taken as they arrive.

    The fixture returns rows reversed on purpose: trusting positional order
    would attach every vector to the wrong chunk, silently poisoning the index.
    """
    embedder = Embedder()
    vectors = await embedder.embed(["a", "b", "c"])
    # The fixture encodes the input position in the vector's value.
    assert [v[0] for v in vectors] == [0.0, 0.01, 0.02]


@pytest.mark.asyncio
async def test_embed_rejects_truncated_response(mock_llamacpp_client) -> None:
    """Fewer vectors than inputs must raise, not silently misalign."""
    from unittest.mock import AsyncMock, MagicMock

    short = MagicMock()
    short.status_code = 200
    short.raise_for_status = MagicMock()
    short.json.return_value = {"data": [{"index": 0, "embedding": [0.0] * 1024}]}
    mock_llamacpp_client.post = AsyncMock(return_value=short)

    embedder = Embedder()
    with pytest.raises(RuntimeError, match="1 vectors for 3 inputs"):
        await embedder.embed(["a", "b", "c"])


@pytest.mark.asyncio
async def test_embed_empty_list_makes_no_request(mock_llamacpp_client) -> None:
    embedder = Embedder()
    assert await embedder.embed([]) == []
    assert mock_llamacpp_client.post.await_count == 0


def test_unknown_provider_is_rejected(monkeypatch) -> None:
    monkeypatch.setattr(settings, "EMBEDDING_PROVIDER", "wrong")
    with pytest.raises(ValueError, match="Unknown EMBEDDING_PROVIDER"):
        Embedder()
