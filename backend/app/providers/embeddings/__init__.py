"""Embedding provider registry. The active provider is fixed by EMBEDDING_PROVIDER in .env."""
from app.config import settings
from app.providers.embeddings.base import EmbeddingProvider, normalize
from app.providers.embeddings.gemini_emb import GeminiEmbeddings
from app.providers.embeddings.openai_emb import OpenAIEmbeddings
from app.providers.embeddings.voyage_emb import VoyageEmbeddings

_PROVIDERS: dict[str, EmbeddingProvider] = {
    p.name: p for p in (GeminiEmbeddings(), OpenAIEmbeddings(), VoyageEmbeddings())
}


def active_provider() -> EmbeddingProvider:
    return _PROVIDERS[settings.embedding_provider]


def embed_texts(texts: list[str], kind: str) -> list[list[float]]:
    """Embed `texts` in batches using the configured provider/model/dimension."""
    provider = active_provider()
    size = max(1, settings.embedding_batch_size)
    out: list[list[float]] = []
    for i in range(0, len(texts), size):
        out.extend(
            provider.embed_batch(
                texts[i : i + size], kind, settings.embedding_model, settings.embedding_dim
            )
        )
    return out


__all__ = ["EmbeddingProvider", "active_provider", "embed_texts", "normalize"]
