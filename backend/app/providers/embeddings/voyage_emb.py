"""Voyage AI embeddings (voyageai SDK) - the embeddings provider Anthropic recommends for Claude users.

Voyage models only accept specific output dimensions (see the model's docs), so set
EMBEDDING_DIM to a supported value, e.g. 1024, together with EMBEDDING_MODEL.
"""
import voyageai

from app.config import settings
from app.providers.errors import ProviderNotConfigured
from app.providers.embeddings.base import EmbeddingProvider, normalize
from app.providers.retry import call_with_retries
from app.services.usage import report_tokens

_client: voyageai.Client | None = None


def _get_client() -> voyageai.Client:
    global _client
    if not settings.voyage_api_key:
        raise ProviderNotConfigured("VOYAGE_API_KEY is not set in .env (needed for Voyage embeddings)")
    if _client is None:
        _client = voyageai.Client(api_key=settings.voyage_api_key)
    return _client


class VoyageEmbeddings(EmbeddingProvider):
    name = "voyage"

    def embed_batch(self, texts, kind, model, dim):
        client = _get_client()

        def _call():
            result = client.embed(texts, model=model, input_type=kind, output_dimension=dim)
            vectors = [normalize(list(v)) for v in result.embeddings]
            if len(vectors) != len(texts):
                raise RuntimeError("Voyage returned a different number of embeddings than inputs")
            reported = getattr(result, "total_tokens", None)
            if reported is not None:
                report_tokens(reported)
            return vectors

        return call_with_retries(_call, max_attempts=5, label="Voyage embeddings")
