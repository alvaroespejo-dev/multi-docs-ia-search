"""Gemini embeddings (google-genai SDK)."""
from google import genai
from google.genai import types

from app.config import settings
from app.providers.errors import ProviderNotConfigured
from app.providers.embeddings.base import EmbeddingProvider, normalize
from app.providers.retry import call_with_retries

_client: genai.Client | None = None

_TASK_TYPES = {"document": "RETRIEVAL_DOCUMENT", "query": "RETRIEVAL_QUERY"}


def _get_client() -> genai.Client:
    global _client
    if not settings.gemini_api_key:
        raise ProviderNotConfigured("GEMINI_API_KEY is not set in .env (needed for Gemini embeddings)")
    if _client is None:
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


class GeminiEmbeddings(EmbeddingProvider):
    name = "gemini"

    def embed_batch(self, texts, kind, model, dim):
        client = _get_client()

        def _call():
            result = client.models.embed_content(
                model=model,
                contents=texts,
                config=types.EmbedContentConfig(
                    task_type=_TASK_TYPES[kind],
                    output_dimensionality=dim,
                ),
            )
            # Gemini only returns unit-length vectors at 3072 dims, so normalize ourselves.
            vectors = [normalize(list(e.values)) for e in result.embeddings]
            if len(vectors) != len(texts):
                raise RuntimeError("Gemini returned a different number of embeddings than inputs")
            return vectors

        return call_with_retries(_call, max_attempts=5, label="Gemini embeddings")
