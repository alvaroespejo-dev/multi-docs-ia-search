"""OpenAI embeddings (openai SDK). Uses the `dimensions` parameter to match EMBEDDING_DIM."""
from openai import OpenAI

from app.config import settings
from app.providers.errors import ProviderNotConfigured
from app.providers.embeddings.base import EmbeddingProvider, normalize
from app.providers.retry import call_with_retries
from app.services.usage import report_tokens

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if not settings.openai_api_key:
        raise ProviderNotConfigured("OPENAI_API_KEY is not set in .env (needed for OpenAI embeddings)")
    if _client is None:
        _client = OpenAI(api_key=settings.openai_api_key, max_retries=1)
    return _client


class OpenAIEmbeddings(EmbeddingProvider):
    name = "openai"

    def embed_batch(self, texts, kind, model, dim):
        client = _get_client()

        def _call():
            response = client.embeddings.create(model=model, input=texts, dimensions=dim)
            vectors = [normalize(list(item.embedding)) for item in response.data]
            if len(vectors) != len(texts):
                raise RuntimeError("OpenAI returned a different number of embeddings than inputs")
            reported = getattr(getattr(response, "usage", None), "total_tokens", None)
            if reported is not None:
                report_tokens(reported)
            return vectors

        return call_with_retries(_call, max_attempts=5, label="OpenAI embeddings")
