"""Tests for the chat/embedding provider registries and the LangGraph RAG flow (no network, no DB)."""
import pytest

from app.config import settings
from app.providers import llm as llm_registry
from app.providers.llm import ProviderUnavailable
from app.services import rag as rag_service
from app.services.rag import RetrievedChunk


@pytest.fixture
def keys(monkeypatch):
    """Configure all three chat providers with fake keys/models."""
    monkeypatch.setattr(settings, "gemini_api_key", "g-key")
    monkeypatch.setattr(settings, "anthropic_api_key", "a-key")
    monkeypatch.setattr(settings, "openai_api_key", "o-key")
    monkeypatch.setattr(settings, "gemini_models", "gem-1,gem-2")
    monkeypatch.setattr(settings, "claude_models", "claude-x,claude-y")
    monkeypatch.setattr(settings, "openai_models", "gpt-x")
    monkeypatch.setattr(settings, "default_llm_provider", "claude")


def test_only_configured_providers_are_available(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "anthropic_api_key", "a-key")
    monkeypatch.setattr(settings, "openai_api_key", "")
    names = [p["name"] for p in llm_registry.available_providers()]
    assert names == ["claude"]


def test_openai_needs_models_even_with_key(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "o-key")
    monkeypatch.setattr(settings, "openai_models", "")
    assert "openai" not in [p["name"] for p in llm_registry.available_providers()]


def test_resolve_defaults_and_explicit_choice(keys):
    assert llm_registry.resolve(None, None) == ("claude", "claude-x")
    assert llm_registry.resolve("gemini", None) == ("gemini", "gem-1")
    assert llm_registry.resolve("openai", "gpt-x") == ("openai", "gpt-x")


def test_resolve_rejects_unknown_provider_or_model(keys):
    with pytest.raises(ProviderUnavailable):
        llm_registry.resolve("mistral", None)
    with pytest.raises(ProviderUnavailable):
        llm_registry.resolve("claude", "not-a-model")
    with pytest.raises(ProviderUnavailable):
        llm_registry.resolve(None, "claude-x")  # model without provider


def test_resolve_with_nothing_configured(monkeypatch):
    for key in ("gemini_api_key", "anthropic_api_key", "openai_api_key"):
        monkeypatch.setattr(settings, key, "")
    with pytest.raises(ProviderUnavailable):
        llm_registry.resolve(None, None)
    assert llm_registry.default_selection() is None


def test_generate_dispatches_to_the_selected_provider(keys, monkeypatch):
    calls = []

    def fake_generate(self, model, system_prompt, user_prompt, temperature, max_output_tokens):
        calls.append((self.name, model, system_prompt, user_prompt))
        return f"answer from {self.name}"

    for provider in llm_registry._PROVIDERS.values():
        monkeypatch.setattr(type(provider), "generate", fake_generate)

    assert llm_registry.generate("sys", "usr", provider="openai", model="gpt-x") == "answer from openai"
    assert llm_registry.generate("sys", "usr") == "answer from claude"  # default provider
    assert calls[0][:2] == ("openai", "gpt-x")
    assert calls[1][:2] == ("claude", "claude-x")


def test_embedding_signature_tracks_provider_model_and_dim(monkeypatch):
    monkeypatch.setattr(settings, "embedding_provider", "voyage")
    monkeypatch.setattr(settings, "embedding_model", "voyage-x")
    monkeypatch.setattr(settings, "embedding_dim", 1024)
    assert settings.embedding_signature == "voyage:voyage-x:1024"


# ---------------------------------------------------------------------------
# RAG graph (fake retrieval + fake generation)
# ---------------------------------------------------------------------------

def _chunk(i=1):
    return RetrievedChunk(
        chunk_id=i, document_id=1, filename="doc.pdf", page_number=3,
        chunk_index=i, text="Students need 75% attendance.", score=0.9,
    )


def _run_ask(question, retrieve_results, history=None, generate_fn=None, provider=None, model=None):
    """Run rag.ask with retrieve_chunks replaced by a scripted fake."""
    queries = []
    results = list(retrieve_results)

    def fake_retrieve(query, db, top_k=None, embed_fn=None):
        queries.append(query)
        return results.pop(0) if results else []

    original = rag_service.retrieve_chunks
    rag_service.retrieve_chunks = fake_retrieve
    try:
        response = rag_service.ask(
            question, db=None, history=history, generate_fn=generate_fn, provider=provider, model=model
        )
    finally:
        rag_service.retrieve_chunks = original
    return response, queries


def test_graph_answers_with_valid_citations_and_passes_provider_model():
    seen = []

    def gen(system, user, **kwargs):
        seen.append(kwargs)
        return "Attendance must be 75% [1] and also [7]."

    response, queries = _run_ask(
        "What is the attendance rule?", [[_chunk()]], generate_fn=gen, provider="claude", model="claude-x"
    )
    assert queries == ["What is the attendance rule?"]
    assert response.answer == "Attendance must be 75% [1] and also."
    assert [c.page_number for c in response.citations] == [3]
    assert response.chunks_retrieved == 1
    assert seen == [{"provider": "claude", "model": "claude-x"}]


def test_graph_rewrites_follow_up_questions_using_history():
    prompts = []

    def gen(system, user, **kwargs):
        prompts.append(system)
        if system.startswith("You rewrite follow-up"):
            return "What happens if attendance falls below 75%?"
        return "Students get a warning [1]."

    history = [
        {"role": "user", "content": "What is the attendance rule?"},
        {"role": "assistant", "content": "It must be 75% [1]."},
    ]
    response, queries = _run_ask("And if I fall below it?", [[_chunk()]], history=history, generate_fn=gen)
    assert queries == ["What happens if attendance falls below 75%?"]
    assert response.citations and response.answer == "Students get a warning [1]."


def test_graph_retries_once_with_a_reformulated_query_then_gives_up(monkeypatch):
    monkeypatch.setattr(settings, "rag_max_retrieval_attempts", 2)

    def gen(system, user, **kwargs):
        return "synonym query" if system.startswith("The previous search") else "unused"

    response, queries = _run_ask("obscure question", [[], []], generate_fn=gen)
    assert queries == ["obscure question", "synonym query"]
    assert response.answer == rag_service.NO_CONTEXT_ANSWER
    assert response.citations == [] and response.chunks_retrieved == 0


def test_graph_recovers_on_the_retry(monkeypatch):
    monkeypatch.setattr(settings, "rag_max_retrieval_attempts", 2)

    def gen(system, user, **kwargs):
        return "better words" if system.startswith("The previous search") else "Found it [1]."

    response, queries = _run_ask("vague question", [[], [_chunk()]], generate_fn=gen)
    assert queries == ["vague question", "better words"]
    assert response.answer == "Found it [1]." and len(response.citations) == 1


def test_graph_retry_can_be_disabled(monkeypatch):
    monkeypatch.setattr(settings, "rag_max_retrieval_attempts", 1)
    response, queries = _run_ask("question", [[]], generate_fn=lambda s, u, **k: "x")
    assert queries == ["question"]
    assert response.answer == rag_service.NO_CONTEXT_ANSWER


def test_graph_small_talk_skips_retrieval():
    response, queries = _run_ask("hello", [], generate_fn=lambda s, u, **k: "Hi! Ask me about your documents.")
    assert queries == []
    assert response.answer.startswith("Hi!") and response.chunks_retrieved == 0
