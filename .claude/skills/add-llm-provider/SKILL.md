---
name: add-llm-provider
description: Add a new chat (answer generation) provider or embeddings provider to MultiDocsIASearch. Use when the user wants to support another AI service or model family.
argument-hint: "<provider name, chat or embeddings>"
user-invocable: true
---

# Add a provider

Follow SDD: if this is a new capability, first create a spec (`/speckit-specify`) and plan. Then:

## Chat provider (`backend/app/providers/llm/`)
1. Verify the vendor's current Python SDK usage and model IDs in its official docs (do not guess parameters).
2. Add `<name>_llm.py` with a class extending `LLMProvider` (`name`, `label`, `is_configured`, `models`, `generate`). Create the client lazily; raise `ProviderNotConfigured("<KEY> is not set in .env")` when the key is empty; wrap the SDK call in `call_with_retries`. Do not send sampling parameters a model may reject.
3. Register it in `_PROVIDERS` in `providers/llm/__init__.py` and add its name to `SUPPORTED_LLM_PROVIDERS` in `config.py`.
4. Settings: `<name>_api_key` and `<name>_models` in `config.py` (extend `models_for` / `api_key_for`), then the same variables - empty keys, example model list - in `.env.example`.
5. Add the SDK to `backend/requirements.txt` with an exact version checked on PyPI.
6. Tests in `backend/tests/test_providers.py`: availability only with key and models, `resolve` accepts/rejects, dispatch via a fake `generate`.
7. The frontend selector is data-driven (`GET /chat/models`); no UI change is needed unless the label needs styling.

## Embeddings provider (`backend/app/providers/embeddings/`)
1. Add `<name>_emb.py` extending `EmbeddingProvider.embed_batch(texts, kind, model, dim)`; return unit-length vectors of exactly `dim` (use `normalize`); `kind` is `"document"` or `"query"`.
2. Register in `providers/embeddings/__init__.py` and `SUPPORTED_EMBEDDING_PROVIDERS`; document which `EMBEDDING_DIM` values the model supports in `.env.example`.
3. Remind the user that switching the embedding provider requires re-indexing (`reindex-documents` skill).

Finish with `docker compose exec backend pytest -q` and update `specs/<feature>/tasks.md`.
