"""Embedding generation.

Two backends, selected by ``EMBEDDING_PROVIDER``:

* ``llamacpp`` (default) — the self-hosted llama.cpp embedding server, an
  OpenAI-compatible ``/v1/embeddings`` endpoint that accepts a whole batch in
  one request.
* ``ollama`` — the legacy path, one HTTP round-trip per text.

Embeddings are configured separately from the extraction LLM
(``KG_LLM_PROVIDER``) because they are the one choice that cannot be changed
freely: the Redis index is sized to the model's output width, so switching
provider or model means rebuilding it.
"""

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import settings
from utils.logger import logger


class Embedder:
    """Generates embeddings from the configured provider."""

    def __init__(self) -> None:
        self.provider = settings.EMBEDDING_PROVIDER.lower().strip()
        if self.provider == "llamacpp":
            self.base_url = settings.LLAMACPP_EMBEDDING_BASE_URL
            self.model = settings.LLAMACPP_EMBEDDING_MODEL
        elif self.provider == "ollama":
            self.base_url = settings.OLLAMA_BASE_URL
            self.model = settings.OLLAMA_EMBEDDING_MODEL
        else:
            raise ValueError(
                f"Unknown EMBEDDING_PROVIDER={settings.EMBEDDING_PROVIDER!r} "
                "(supported: 'llamacpp', 'ollama')"
            )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of texts.

        Args:
            texts: Texts to embed.

        Returns:
            One vector per input text, in the same order, each of
            ``settings.REDIS_VECTOR_DIM`` dimensions.
        """
        if not texts:
            return []
        if self.provider == "llamacpp":
            # One request for the whole batch: the server processes them in a
            # single forward pass, which is far cheaper than a round-trip per
            # text (measured: 64 texts / 1142 tokens in 0.58 s).
            data = await self._post_embeddings(texts)
            # Parsing is deliberately outside the retry: a malformed or
            # truncated response is a contract violation, not a transient
            # fault, and retrying it just delays the error by ~15 seconds.
            return self._parse_embeddings(data, texts)
        vectors: list[list[float]] = []
        for text in texts:
            vec = await self._embed_single(text)
            vectors.append(vec)
        return vectors

    @retry(
        stop=stop_after_attempt(settings.MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        reraise=True,
    )
    async def _post_embeddings(self, texts: list[str]) -> dict:
        """POST a batch to the OpenAI-compatible ``/v1/embeddings`` endpoint."""
        headers = (
            {"Authorization": f"Bearer {settings.LLAMACPP_API_KEY}"}
            if settings.LLAMACPP_API_KEY
            else None
        )
        async with httpx.AsyncClient(timeout=settings.LLAMACPP_TIMEOUT_SECONDS) as client:
            response = await client.post(
                f"{self.base_url.rstrip('/')}/v1/embeddings",
                headers=headers,
                json={"model": self.model, "input": texts},
            )
            response.raise_for_status()
            return response.json()

    def _parse_embeddings(self, data: dict, texts: list[str]) -> list[list[float]]:
        """Validate the response and return one vector per input, in order."""
        try:
            rows = data["data"]
        except (KeyError, TypeError) as exc:
            raise RuntimeError(f"unexpected embeddings response shape: {exc}") from exc

        if len(rows) != len(texts):
            raise RuntimeError(
                f"embeddings endpoint returned {len(rows)} vectors for {len(texts)} inputs"
            )
        # The OpenAI shape carries an explicit index; sort by it rather than
        # trusting positional order. A silently permuted batch would attach
        # every vector to the wrong chunk — a corruption nothing downstream
        # would catch.
        rows = sorted(rows, key=lambda r: r.get("index", 0))
        vectors = [list(row["embedding"]) for row in rows]

        logger.debug(
            "embeddings_generated",
            provider=self.provider,
            model=self.model,
            n=len(vectors),
            dim=len(vectors[0]) if vectors else 0,
        )
        return vectors

    @retry(
        stop=stop_after_attempt(settings.MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        reraise=True,
    )
    async def _embed_single(self, text: str) -> list[float]:
        """Call Ollama embed endpoint for a single text.

        Supports both the current API (POST /api/embed, field "input") and the
        legacy API (POST /api/embeddings, field "prompt") that was removed in
        recent Ollama releases.
        """
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Try the current Ollama API first (>= 0.1.30)
            response = await client.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model, "input": text},
            )
            if response.status_code == 404:
                body = response.json() if response.content else {}
                error_msg = body.get("error", "")
                if "not found" in error_msg.lower() and "model" in error_msg.lower():
                    # Model is not pulled — raise immediately, no point falling back
                    raise RuntimeError(
                        f"Ollama model '{self.model}' not found. "
                        f"Run: ollama pull {self.model}"
                    )
                # Endpoint doesn't exist → fall back to legacy API (Ollama < 0.1.30)
                response = await client.post(
                    f"{self.base_url}/api/embeddings",
                    json={"model": self.model, "prompt": text},
                )
                response.raise_for_status()
                data = response.json()
                vector: list[float] = data["embedding"]
            else:
                response.raise_for_status()
                data = response.json()
                # New API returns {"embeddings": [[...]], ...}
                vector = data["embeddings"][0]

            logger.debug("embedding_generated", model=self.model, dim=len(vector))
            return vector
