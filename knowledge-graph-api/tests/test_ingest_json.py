"""Tests for the POST /ingest/json route."""

from __future__ import annotations

import os
from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest

from api.routes.ingest import ingest_json
from api.schemas import IngestJsonRequest
from pipeline.ingest import IngestResult


@pytest.mark.asyncio
async def test_ingest_json_serialises_payload_and_invokes_pipeline() -> None:
    """The handler should write a .txt with title+body+metadata, call the pipeline, and clean up."""

    captured: dict[str, str] = {}

    async def fake_ingest(file_path: str, thread_id: str, options) -> IngestResult:
        captured["file_path"] = file_path
        captured["thread_id"] = thread_id
        captured["skip_existing"] = options.skip_existing
        with open(file_path, encoding="utf-8") as f:
            captured["content"] = f.read()
        return IngestResult(
            document_id="doc_test",
            chunks_processed=2,
            chunks_skipped=0,
            entities_extracted=0,
            relations_extracted=0,
            nodes_created=0,
            edges_created=0,
            processing_time_ms=10.0,
            errors=[],
        )

    with patch("api.routes.ingest.IngestionPipeline") as cls:
        cls.return_value.ingest = AsyncMock(side_effect=fake_ingest)

        body = IngestJsonRequest(
            title="Apple beats earnings",
            body="Q4 revenue up 5% YoY thanks to Services.",
            url="https://reuters.example/article/123",
            source="Reuters",
            published_at=datetime(2026, 1, 23, 14, 30, 0),
            namespace="news-us-eu",
        )
        result = await ingest_json(body)

    assert result.document_id == "doc_test"
    assert result.chunks_processed == 2
    assert captured["thread_id"] == "news-us-eu"
    assert captured["skip_existing"] is True

    content = captured["content"]
    assert content.startswith("Apple beats earnings\n\n")
    assert "Q4 revenue up 5% YoY" in content
    assert "Source: Reuters" in content
    assert "https://reuters.example/article/123" in content
    assert "Published: 2026-01-23T14:30:00" in content

    # Tempfile must have been unlinked.
    assert not os.path.exists(captured["file_path"])


@pytest.mark.asyncio
async def test_ingest_json_propagates_pipeline_value_error() -> None:
    """ValueError from the pipeline becomes a 400."""
    from fastapi import HTTPException

    with patch("api.routes.ingest.IngestionPipeline") as cls:
        cls.return_value.ingest = AsyncMock(side_effect=ValueError("unsupported mime"))

        body = IngestJsonRequest(
            title="t",
            body="b",
            url="https://example.com/x",
            source="X",
            published_at=datetime(2026, 1, 1),
            namespace="ns",
        )
        with pytest.raises(HTTPException) as exc:
            await ingest_json(body)

    assert exc.value.status_code == 400
    assert "unsupported mime" in exc.value.detail
