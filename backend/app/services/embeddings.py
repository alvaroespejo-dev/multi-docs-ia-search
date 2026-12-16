"""Embedding facade shared by ingestion (documents) and chat (queries).

The actual work is done by the provider selected with EMBEDDING_PROVIDER (see app/providers/embeddings).
`embed_documents` / `embed_query` / `normalize` keep their original names because ingestion,
retrieval and the tests look them up on this module at call time.
"""
from app.config import settings
from app.providers.embeddings import embed_texts, normalize  # noqa: F401  (normalize re-exported)
from app.services import usage


def embed_and_record(texts: list[str], input_type: str, kind: str) -> list[list[float]]:
    """Embed and store one usage event for the call (kind: document_embedding or query_embedding)."""
    usage.begin_report()
    vectors = embed_texts(texts, input_type)
    reported = usage.take_report()
    if reported is None:
        tokens, estimated = sum(usage.estimate_tokens(t) for t in texts), True
    else:
        tokens, estimated = reported, False
    usage.record(settings.embedding_provider, settings.embedding_model, tokens, 0, estimated, default_kind=kind)
    return vectors


def embed_documents(texts: list[str]) -> list[list[float]]:
    return embed_and_record(texts, "document", "document_embedding")


def embed_query(text: str) -> list[float]:
    return embed_and_record([text], "query", "query_embedding")[0]
