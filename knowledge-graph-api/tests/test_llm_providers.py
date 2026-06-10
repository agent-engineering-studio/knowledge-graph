"""Tests for the LLM provider abstraction (Ollama + Anthropic + factory)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from config.settings import settings
from pipeline.llm.anthropic_provider import AnthropicProvider, _strip_code_fences
from pipeline.llm.factory import get_llm_provider
from pipeline.llm.ollama_provider import OllamaProvider


@pytest.mark.asyncio
async def test_ollama_provider_calls_chat_endpoint(mock_ollama_client) -> None:
    """OllamaProvider POSTs to /api/chat and returns the message content."""
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {"message": {"content": '{"entities": []}'}}
    resp.raise_for_status = MagicMock()
    mock_ollama_client.post = AsyncMock(return_value=resp)

    provider = OllamaProvider(base_url="http://o:11434", model="llama3")
    result = await provider.chat_json("sys", "user")

    assert result == '{"entities": []}'
    call = mock_ollama_client.post.await_args
    assert call.args[0] == "http://o:11434/api/chat"
    payload = call.kwargs["json"]
    assert payload["model"] == "llama3"
    assert payload["format"] == "json"
    assert payload["messages"][0] == {"role": "system", "content": "sys"}
    assert payload["messages"][1] == {"role": "user", "content": "user"}


@pytest.mark.asyncio
async def test_anthropic_provider_calls_messages_api() -> None:
    """AnthropicProvider invokes messages.create and returns concatenated text."""
    fake_block = MagicMock()
    fake_block.text = '{"entities": []}'
    fake_response = MagicMock()
    fake_response.content = [fake_block]

    fake_client = MagicMock()
    fake_client.messages.create = AsyncMock(return_value=fake_response)

    with patch(
        "pipeline.llm.anthropic_provider.AsyncAnthropic",
        return_value=fake_client,
    ):
        provider = AnthropicProvider(api_key="sk-test", model="claude-haiku-4-5")
        text = await provider.chat_json("sys", "user")

    assert text == '{"entities": []}'
    kwargs = fake_client.messages.create.await_args.kwargs
    assert kwargs["model"] == "claude-haiku-4-5"
    assert kwargs["messages"] == [{"role": "user", "content": "user"}]
    # Reinforcement appended to enforce JSON-only output.
    assert kwargs["system"].startswith("sys")
    assert "raw JSON only" in kwargs["system"]


@pytest.mark.asyncio
async def test_anthropic_provider_strips_code_fences() -> None:
    """Models occasionally wrap JSON in ```json … ``` — we strip them."""
    fake_block = MagicMock()
    fake_block.text = '```json\n{"entities": []}\n```'
    fake_response = MagicMock()
    fake_response.content = [fake_block]

    fake_client = MagicMock()
    fake_client.messages.create = AsyncMock(return_value=fake_response)

    with patch(
        "pipeline.llm.anthropic_provider.AsyncAnthropic",
        return_value=fake_client,
    ):
        provider = AnthropicProvider(api_key="sk-test")
        text = await provider.chat_json("sys", "user")

    assert text == '{"entities": []}'


def test_strip_code_fences_passthrough() -> None:
    """No fences = no change."""
    assert _strip_code_fences('{"a": 1}') == '{"a": 1}'


def test_anthropic_provider_rejects_missing_key(monkeypatch) -> None:
    """Construction must fail loudly when the key is missing."""
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        AnthropicProvider()


def test_factory_returns_ollama_by_default(monkeypatch) -> None:
    monkeypatch.setattr(settings, "KG_LLM_PROVIDER", "ollama")
    assert isinstance(get_llm_provider(), OllamaProvider)


def test_factory_returns_anthropic_when_configured(monkeypatch) -> None:
    monkeypatch.setattr(settings, "KG_LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "sk-test")
    with patch("pipeline.llm.anthropic_provider.AsyncAnthropic"):
        provider = get_llm_provider()
    assert isinstance(provider, AnthropicProvider)


def test_factory_rejects_unknown_provider(monkeypatch) -> None:
    monkeypatch.setattr(settings, "KG_LLM_PROVIDER", "wrong")
    with pytest.raises(ValueError, match="Unknown KG_LLM_PROVIDER"):
        get_llm_provider()
