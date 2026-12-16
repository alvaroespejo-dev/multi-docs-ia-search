# Implementation Plan: MultiDocsIASearch Base

**Spec**: [spec.md](spec.md) | **Constitution**: [../../.specify/memory/constitution.md](../../.specify/memory/constitution.md)

## Architecture

```
React SPA (Vite, nginx :80) --/api--> FastAPI --> PostgreSQL 16 + pgvector
                                         |
                    +--------------------+---------------------+
                    | services/ingestion  | services/rag (LangGraph graph in rag_graph.py)
                    | PDF -> chunks ->    | classify -> rewrite -> retrieve -> (reformulate)
                    | embeddings          | -> generate -> validate citations
                    +----------+----------+----------+----------+
                               |                     |
                  providers/embeddings          providers/llm
                  gemini | openai | voyage      gemini | claude | openai
```

## Key Decisions
| Decision | Rationale |
|---|---|
| Provider interfaces in `app/providers/{llm,embeddings}` | Add/replace providers without touching the RAG graph (Constitution IV). |
| Chat provider chosen per request, stored on the conversation | Selector in the UI; conversations remember their model. |
| Embedding provider fixed per installation, signature stored per document | Prevents mixing vector spaces; enables `needs_reindex` (Constitution VI). |
| `rag.ask()` keeps its signature and builds the graph per call from injected functions | Existing routers/tests keep working; tests patch `rag.generate` / `rag.retrieve_chunks`. |
| Missing keys raise `ProviderNotConfigured` -> HTTP 400 naming the variable | Clear setup errors instead of a generic 502. |
| Host ports configurable in `.env`; DB published on 5433 by default | Avoids clashes with a local PostgreSQL on 5432 or other stacks. |
| Claude adapter: adaptive thinking + `effort` from settings, no sampling params | Current Claude models reject `temperature`/`top_p`. |
| No LangChain beyond text splitters; no LangGraph checkpointer | History is already stored in `chat_messages`. |

## Data Model Changes (vs. sample)
- `documents.embedding_model` (embedding signature at indexing time)
- `chat_sessions.provider`, `chat_sessions.model`
- `document_chunks.embedding` dimension follows `EMBEDDING_DIM` (auto-resized at startup)

## API Changes (vs. sample)
- `GET /chat/models` - configured providers/models and the default
- `POST /chat/ask` - optional `provider`, `model`; response includes them
- `POST /documents/{id}/reindex`, `POST /documents/reindex-all` (admin)
- `DocumentOut.embedding_model`, `DocumentOut.needs_reindex`; `SessionOut/SessionDetailOut.provider|model`

## Testing Strategy
`pytest` inside the backend container; real PostgreSQL for DB tests (throwaway databases), fakes for every AI call.
New tests: `backend/tests/test_providers.py` (registry, dispatch, embedding signature, LangGraph flows).
