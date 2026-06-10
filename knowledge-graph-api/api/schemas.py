"""Request and response schemas for the API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, HttpUrl


class IngestRequest(BaseModel):
    """Body for POST /ingest."""

    file_path: str
    thread_id: str
    skip_existing: bool = True


class IngestJsonRequest(BaseModel):
    """Body for POST /ingest/json — structured news ingestion.

    Designed for ingesting financial news (or any short structured
    document) without writing a file to disk on the client side. The
    server serialises the payload to a .txt file and feeds it through
    the standard ingestion pipeline.
    """

    model_config = ConfigDict(extra="forbid")

    title: str
    body: str
    url: HttpUrl
    source: str
    published_at: datetime
    namespace: str
    skip_existing: bool = True


class QueryRequest(BaseModel):
    """Body for POST /query and POST /query/stream."""

    query: str
    thread_id: str
    top_k: int = 10
    max_hops: int = 2


class HealthResponse(BaseModel):
    """Response for GET /health."""

    status: str
    neo4j: bool
    redis: bool
    # ``ollama`` stays for backward compatibility with existing clients.
    # When KG_LLM_PROVIDER=anthropic this field reports the Anthropic
    # API reachability instead, and ``llm_provider`` identifies which.
    ollama: bool
    llm_provider: str = "ollama"
