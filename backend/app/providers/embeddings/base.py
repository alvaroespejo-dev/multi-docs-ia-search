"""Common interface for embedding providers."""
import math
from abc import ABC, abstractmethod


def normalize(vec: list[float]) -> list[float]:
    """Scale a vector to unit length so cosine scores are comparable across providers."""
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec] if norm else vec


class EmbeddingProvider(ABC):
    name: str

    @abstractmethod
    def embed_batch(self, texts: list[str], kind: str, model: str, dim: int) -> list[list[float]]:
        """Embed one batch. `kind` is "document" (indexing) or "query" (searching).

        Must return exactly one unit-length vector of length `dim` per input text.
        """
