"""Abstract LLM provider interface for extraction-time chat calls."""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Provider contract for the extraction LLM.

    Implementations must return the raw JSON string emitted by the model
    so the caller can ``json.loads`` it. Any parse-error tolerance lives
    in the caller, not the provider — providers should NOT wrap parsing.
    """

    @abstractmethod
    async def chat_json(self, system: str, user: str) -> str:
        """Send a chat completion and return the raw response text.

        Args:
            system: System prompt (instructions + schema + examples).
            user: User content (the text chunk to extract from).

        Returns:
            The model's raw textual output — expected to be JSON, but the
            provider does not validate that.
        """
