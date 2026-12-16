# Tasks: MultiDocsIASearch Base

**Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)
**Legend**: `[P]` can run in parallel | `[x]` done | owner in parentheses (sub-agent used by `implement-feature`)

## Phase 1: Setup
- [x] T001 Initialise repository, Spec Kit (`specify init --here --integration claude`) (orchestrator)
- [x] T002 [P] Copy and rename the sample backend/frontend, compose, render.yaml (backend-dev)
- [x] T003 [P] `.env.example` with all provider keys, models and embedding settings (backend-dev)

## Phase 2: Foundation
- [x] T004 Settings for providers, models, embeddings (`backend/app/config.py`) (backend-dev)
- [x] T005 [P] LLM provider interface + registry + Gemini/Claude/OpenAI adapters (`backend/app/providers/llm/`) (rag-engineer)
- [x] T006 [P] Embedding providers Gemini/OpenAI/Voyage (`backend/app/providers/embeddings/`) (rag-engineer)
- [x] T007 `ProviderNotConfigured` error and 400 mapping (`providers/errors.py`, `routers/chat.py`) (backend-dev)

## Phase 3: US1 + US4 - documents and re-indexing
- [x] T008 Idempotent ingestion storing the embedding signature (`services/ingestion.py`) (backend-dev)
- [x] T009 [P] `POST /documents/{id}/reindex`, `POST /documents/reindex-all` (`routers/documents.py`) (backend-dev)
- [x] T010 [P] Resize vector column when `EMBEDDING_DIM` changes (`db.py`) (backend-dev)
- [x] T011 Documents page: Re-index / Retry buttons and stale banner (`frontend/src/pages/DocumentsPage.jsx`) (frontend-dev)

## Phase 4: US2 + US3 - chat with LangGraph and model choice
- [x] T012 LangGraph RAG graph (`services/rag_graph.py`) and `rag.ask()` wrapper (rag-engineer)
- [x] T013 `GET /chat/models`, provider/model on ask and on sessions (`routers/chat.py`, `schemas.py`, `models.py`) (backend-dev)
- [x] T014 Chat page: provider/model selector, model label on answers (`frontend/src/pages/ChatPage.jsx`, `api.js`) (frontend-dev)
- [x] T015 Tests: providers, dispatch, graph branches (`backend/tests/test_providers.py`) (test-verifier)

## Phase 5: Verification
- [x] T016 Full backend test run (`docker compose exec backend pytest`) (test-verifier)
- [ ] T017 End-to-end check with real API keys: upload a PDF, ask with each configured provider, switch embedding provider and re-index (user, after adding keys to `.env`)

## Dependencies
Phase 2 before Phases 3-4. Within a phase, `[P]` tasks touch different files. T017 needs real keys.

## Next ideas (new specs)
HNSW index, OCR, DOCX/TXT ingestion, per-document permissions, streaming answers, usage dashboard.
