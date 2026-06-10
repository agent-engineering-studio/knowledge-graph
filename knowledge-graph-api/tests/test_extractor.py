"""Tests for pipeline.extractor.EntityExtractor."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from pipeline.extractor import EntityExtractor
from pipeline.llm.base import LLMProvider


class _StubProvider(LLMProvider):
    def __init__(self, response: str) -> None:
        self._response = response

    async def chat_json(self, system: str, user: str) -> str:
        return self._response


@pytest.mark.asyncio
async def test_extract_returns_result() -> None:
    """Extractor should parse a well-formed JSON response into entities."""
    provider = _StubProvider(
        '{"entities": [{"id": "redis", "name": "Redis", "type": "Technology",'
        ' "description": "Data store.", "importance": 0.8, "confidence": 0.9}],'
        ' "relations": []}'
    )

    extractor = EntityExtractor(provider=provider)
    result = await extractor.extract("Redis is an in-memory data store.")
    assert len(result.entities) == 1
    assert result.entities[0].name == "Redis"


@pytest.mark.asyncio
async def test_extract_handles_bad_json() -> None:
    """Extractor should gracefully handle unparseable LLM output."""
    provider = _StubProvider("not json at all")

    extractor = EntityExtractor(provider=provider)
    result = await extractor.extract("Some text")
    assert len(result.entities) == 0
    assert len(result.relations) == 0


@pytest.mark.asyncio
async def test_extract_filters_low_confidence() -> None:
    """Entities below the 0.6 confidence threshold are dropped."""
    provider = _StubProvider(
        '{"entities": ['
        '{"id": "high", "name": "High", "type": "Technology", "description": "x",'
        ' "importance": 0.5, "confidence": 0.9},'
        '{"id": "low", "name": "Low", "type": "Technology", "description": "x",'
        ' "importance": 0.5, "confidence": 0.4}'
        '], "relations": []}'
    )

    extractor = EntityExtractor(provider=provider)
    result = await extractor.extract("anything")
    assert {e.name for e in result.entities} == {"High"}


@pytest.mark.asyncio
async def test_extractor_default_provider_is_resolved_from_factory(monkeypatch) -> None:
    """Without an explicit provider, the extractor pulls one from the factory."""
    sentinel = _StubProvider('{"entities": [], "relations": []}')
    called = {}

    def fake_factory():
        called["yes"] = True
        return sentinel

    monkeypatch.setattr("pipeline.extractor.get_llm_provider", fake_factory)
    captured: dict[str, str] = {}

    original = sentinel.chat_json

    async def spy(system: str, user: str) -> str:
        captured["user"] = user
        return await original(system, user)

    sentinel.chat_json = AsyncMock(side_effect=spy)

    extractor = EntityExtractor()
    await extractor.extract("hello world")

    assert called == {"yes": True}
    assert captured["user"] == "hello world"
