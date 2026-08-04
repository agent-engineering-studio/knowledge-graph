"""Application settings using pydantic-settings."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration loaded from environment variables and .env file."""

    # Neo4j (Graph DB)
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "changeme"
    NEO4J_DATABASE: str = "neo4j"

    # Redis (Vector Store)
    REDIS_URL: str = "redis://localhost:6379"
    REDIS_INDEX_NAME: str = "kg_vectors"
    # Must match the output width of EMBEDDING_PROVIDER's model:
    #   llamacpp + Qwen3-Embedding-0.6B → 1024  (measured, not declared)
    #   ollama   + nomic-embed-text     →  768
    # Changing this invalidates an existing index — see RedisVectorStore.create_index,
    # which refuses to run against an index built at a different width.
    REDIS_VECTOR_DIM: int = 1024

    # LLM provider selection for the extraction stage.
    # "llamacpp" (default) → the self-hosted llama.cpp inference server.
    # "ollama"             → the legacy local-inference behaviour.
    # "anthropic"          → Claude (Haiku by default), opt-in.
    KG_LLM_PROVIDER: str = "llamacpp"

    # Embeddings are selected separately from extraction: they are the one
    # thing that cannot be swapped freely, because the vector index is sized
    # to the model's output width.
    # "llamacpp" (default) or "ollama".
    EMBEDDING_PROVIDER: str = "llamacpp"

    # llama.cpp / llama-swap — OpenAI-compatible, self-hosted.
    # Chat and embeddings are two separate servers on purpose: embeddings must
    # answer in milliseconds and cannot sit behind a model swap that takes
    # minutes.
    LLAMACPP_BASE_URL: str = "http://localhost:8080"
    LLAMACPP_LLM_MODEL: str = "qwen3.5-9b"
    # Empty → falls back to LLAMACPP_LLM_MODEL.
    LLAMACPP_EXTRACTION_MODEL: str = ""
    LLAMACPP_EMBEDDING_BASE_URL: str = "http://localhost:8081"
    LLAMACPP_EMBEDDING_MODEL: str = "qwen3-embedding"
    # Set only if llama-server was started with --api-key.
    LLAMACPP_API_KEY: str = ""
    # A request arriving mid-swap waits for the load to finish; the 17.7 GB
    # batch model needs ~2 minutes from spinning disk just to reach VRAM.
    LLAMACPP_TIMEOUT_SECONDS: float = 600.0

    # Ollama (Inference API locale)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_LLM_MODEL: str = "llama3"
    # Dedicated model for entity/relation extraction during ingestion.
    # Smaller/faster models (e.g. qwen2.5:7b) work well here because the
    # task is structured JSON output guided by few-shot examples.
    # Falls back to OLLAMA_LLM_MODEL if not set.
    OLLAMA_EXTRACTION_MODEL: str = ""
    OLLAMA_EMBEDDING_MODEL: str = "nomic-embed-text"

    # Anthropic (used when KG_LLM_PROVIDER=anthropic)
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_EXTRACTION_MODEL: str = "claude-haiku-4-5"

    # App
    CHUNK_SIZE: int = 1024
    CHUNK_OVERLAP: int = 128
    MAX_RETRIES: int = 5
    LOG_LEVEL: str = "INFO"
    DEBUG: bool = False

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }


settings = Settings()
