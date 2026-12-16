# MultiDocsIASearch

RAG platform: users upload PDFs, then ask questions and get answers with citations from the model they choose
(Gemini, Claude or ChatGPT). Based on the `document-intelligence-rag` sample.

## Stack
- Backend `backend/`: Python 3.12, FastAPI, SQLAlchemy 2.0, Psycopg 3, JWT, **LangGraph** (RAG flow), pypdf + LangChain text splitters.
- DB: PostgreSQL 16 + pgvector (service `db`, host port `DB_PORT`, default 5433).
- Frontend `frontend/`: React 19, Vite, React Router 7, CSS variables. nginx serves it and proxies `/api` to the backend.
- AI: chat providers in `backend/app/providers/llm/` (gemini, claude, openai); embeddings in `backend/app/providers/embeddings/` (gemini, openai, voyage).
- Deploy: Docker Compose locally, `render.yaml` for Render.

## Commands
```powershell
docker compose up -d --build                       # start db, backend, frontend
docker compose exec backend pytest -q              # backend tests (no network needed)
docker compose up -d --force-recreate backend      # REQUIRED after editing .env
docker compose logs backend --tail 50
```
Ports come from `.env` (`FRONTEND_PORT`, `BACKEND_PORT`, `DB_PORT`). Health: `GET /health`.

## How work is done here (SDD)
1. Read `.specify/memory/constitution.md` - it is binding.
2. New behaviour = new spec in `specs/<NNN-name>/` via `/speckit-specify` -> `/speckit-plan` -> `/speckit-tasks`.
3. Implement with the `implement-feature` skill (it delegates to sub-agents in `.claude/agents/`) or `/speckit-implement`.
4. Done = tests pass and `tasks.md` is updated.

## Sub-agents (`.claude/agents/`)
`backend-dev` (API/DB), `frontend-dev` (React), `rag-engineer` (graph, providers, embeddings), `test-verifier` (tests and health checks).

## Skills (`.claude/skills/`)
`implement-feature` (orchestrates sub-agents from tasks.md), `run-stack`, `add-llm-provider`, `reindex-documents`, plus the `speckit-*` skills.

## Conventions
- Secrets only in `.env` (git-ignored). Never print or commit keys. `.env.example` has empty values.
- Model names come from settings (`GEMINI_MODELS`, `CLAUDE_MODELS`, `OPENAI_MODELS`), never hard-coded in logic.
- Tests never call real AI APIs: patch `app.services.rag.generate` / `retrieve_chunks` or inject `generate_fn`/`embed_fn`.
- Embedding provider/model/dimension is fixed per installation; changing it requires re-indexing (`needs_reindex`).
- Admin-only: upload, delete, re-index documents. First registered user is admin.
- Do not commit unless asked.
- **Language: English only.** All code, identifiers, comments, UI text (labels, buttons, headings, help text, validation and error messages), and docs in `specs/` are written in English. Do not add Spanish text to the app or the codebase, even when the user writes in Spanish.
