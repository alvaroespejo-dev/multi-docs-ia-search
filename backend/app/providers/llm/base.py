"""Common interface for chat (answer generation) providers."""
from abc import ABC, abstractmethod


class LLMProvider(ABC):
    name: str  # machine name used in the API and in .env settings
    label: str  # human-readable name shown in the UI

    @abstractmethod
    def is_configured(self) -> bool:
        """True when the API key (and at least one model) is available."""

    @abstractmethod
    def models(self) -> list[str]:
        """Model IDs offered for this provider (from settings, never hard-coded)."""

    @abstractmethod
    def generate(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_output_tokens: int,
    ) -> str:
        """Return the model's text answer."""
