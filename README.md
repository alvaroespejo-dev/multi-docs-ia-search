# 📚 MultiDocsIASearch

> Ask questions across your PDF documents and get grounded answers with page-level citations, using the AI model you choose: **Gemini**, **Claude** or **ChatGPT**.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.162-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-RAG-1C3C3C)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

**🌐 Live demo** — Web: <https://victorious-river-0c2d77c1e.4.azurestaticapps.net> · API: <https://multidocsapi-gkcadzhtgqh5crg9.westcentralus-01.azurewebsites.net/docs> · Login: `demo@example.com` / `demo1234` (pre-filled on the login page)

---

## 📖 Overview

**MultiDocsIASearch** is a document question-answering platform (RAG, *Retrieval-Augmented Generation*). Users upload PDF documents; the system splits them into chunks, embeds them into a vector store and answers questions by retrieving the most relevant passages and asking the selected language model to answer **only from that context**, citing the document and page of every claim.

The answer pipeline is a **LangGraph** state graph. Chat providers and embedding providers sit behind small adapter interfaces, so switching model vendors is a configuration change, not a code change.

Full technical documentation (architecture, configuration, requirements and troubleshooting) is in [docs/Technical_Manual.md](docs/Technical_Manual.md).

---

## ✨ Features

- 📄 **PDF ingestion** — upload (admin), text extraction page by page (`pypdf`), recursive chunking with overlap, embedding and indexing in the background, with per-document status (`uploaded` → `processing` → `indexed` / `failed`).
- 🔁 **Re-indexing** — per document, or "re-index all stale" when the embedding configuration changes. Stale documents are flagged automatically.
- 💬 **Chat with history** — multi-session conversations, renameable and deletable, with a **provider and model selector** per question.
- 🔎 **Grounded answers with citations** — every answer lists the document, page and excerpt it used; dangling citations are removed by a validation step.
- 🧠 **RAG graph (LangGraph)** — small-talk detection, follow-up question rewriting, pgvector similarity search, one reformulated retry when nothing relevant is found, grounded generation and citation validation.
- 👥 **Roles** — the first registered user becomes **admin** (upload, delete and re-index documents); every other user is a **member** (chat only).
- 🔐 **Authentication** — JWT bearer tokens, passwords hashed with bcrypt.
- 🧪 **Tests without network** — every AI call is replaced by a fake in the test suite.
- 🎯 **Demo mode** — a build-time flag shows the demo account on the login page and pre-fills it.

---

## 📸 Screenshots

| Sign in | Chat welcome screen |
|---|---|
| ![Sign in page](docs/screenshots/login.png) | ![Chat welcome screen](docs/screenshots/chat.png) |

| Chat welcome settings (admin) | Usage and costs (admin) |
|---|---|
| ![Chat welcome settings](docs/screenshots/settings-welcome.png) | ![Usage and costs](docs/screenshots/usage.png) |

---

## 🏛 Architecture

```mermaid
flowchart LR
    U[Browser] -->|HTTPS| FE[React SPA<br/>Vite build]
    FE -->|REST /auth /documents /chat<br/>Bearer JWT| API[FastAPI backend]
    API --> DB[(PostgreSQL 16<br/>+ pgvector)]
    API -->|background task| ING[Ingestion<br/>pypdf + splitter]
    ING -->|embed| EMB[Embeddings<br/>Gemini · OpenAI · Voyage]
    ING --> DB
    API -->|LangGraph| RAG[RAG graph]
    RAG -->|vector search| DB
    RAG -->|generate| LLM[Chat models<br/>Gemini · Claude · OpenAI]
```

### Components

| Layer | Location | Responsibility |
| --- | --- | --- |
| Web SPA | `frontend/` | React 19 + React Router 7. Pages: Login, Documents, Chat. Calls the API through `src/api.js`. |
| API | `backend/app/main.py`, `routers/` | FastAPI app, CORS, `/health`. Routers: `auth`, `documents`, `chat`. |
| Services | `backend/app/services/` | `ingestion` (PDF → chunks → vectors), `retrieval` (pgvector search), `rag` and `rag_graph` (LangGraph pipeline), `llm` and `embeddings` (provider facades). |
| Providers | `backend/app/providers/` | `llm/` (Gemini, Claude, OpenAI) and `embeddings/` (Gemini, OpenAI, Voyage) behind a common interface, with retry and error mapping. |
| Persistence | `backend/app/models.py`, `db.py` | SQLAlchemy 2.0 models: `users`, `documents`, `document_chunks` (vector column), chat sessions and messages. `init_db()` enables pgvector and creates tables on startup. |
| Infrastructure | `docker-compose.yml`, `render.yaml` | Local stack (db, backend, frontend) and Render blueprint. |

### Request flow: asking a question

1. The SPA sends `POST /chat/ask` with the question, the session and the chosen provider/model.
2. The backend loads the last `max_history_messages` messages of the session.
3. The LangGraph graph runs: `classify` → (`small_talk` → END) or `rewrite` → `retrieve`.
4. `retrieve` returns up to `retrieval_top_k` chunks above `retrieval_score_threshold`. With no results, the graph reformulates the query (up to `rag_max_retrieval_attempts`) and then answers "no context".
5. `generate` answers from the retrieved context only; `validate` keeps only citations that match retrieved chunks.
6. The answer, citations and chunks are stored in the session and returned to the SPA.

### Document ingestion

1. `POST /documents` (admin, multipart) stores the files under `UPLOAD_DIR` and returns `202 Accepted` with status `uploaded`.
2. A background task `ingest_document` extracts text per page, splits it (`CHUNK_SIZE` / `CHUNK_OVERLAP`), embeds the chunks in batches (`EMBEDDING_BATCH_SIZE`) and marks the document `indexed` or `failed`.
3. On startup, `recover_stuck_documents()` marks any document left in `processing` by a crash as `failed`, so the UI never waits forever.
4. Each document stores the embedding signature (`provider:model:dim`) it was indexed with. A mismatch with the current configuration sets `needs_reindex`.

---

## 🧱 Tech Stack

**Backend** · Python 3.12 · FastAPI · Uvicorn · SQLAlchemy 2.0 · Psycopg 3 · pgvector · python-jose (JWT) · bcrypt · pydantic-settings · pypdf · LangChain text splitters · LangGraph · google-genai · anthropic · openai · voyageai · httpx · pytest

**Frontend** · React 19 · React Router 7 · Vite 8 · @vitejs/plugin-react · oxlint · CSS variables

**Data** · PostgreSQL 16 with the pgvector extension

**Delivery** · Docker Compose (local) · nginx (serves the SPA and proxies `/api`) · Render blueprint · Azure App Service (API) · Azure Static Web Apps (SPA) · GitHub Actions

---

## 📋 Requirements

- **Docker Desktop** (Docker Compose v2) — for the local stack.
- At least **one AI API key**: `GEMINI_API_KEY`, `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`. Embeddings need the key of the embedding provider (`EMBEDDING_PROVIDER`, default `gemini`).
- For development outside Docker: Python 3.12, Node.js 20+ and a PostgreSQL 16 instance with the pgvector extension.

---

## 🚀 Getting Started

```powershell
git clone https://github.com/alvaroespejo-dev/multi-docs-ia-search.git
cd multi-docs-ia-search
Copy-Item .env.example .env
```

Edit `.env`:

1. Set `JWT_SECRET` (`python -c "import secrets; print(secrets.token_hex(32))"`).
2. Add the key(s) you have. A chat provider appears in the selector only if its key is set. For ChatGPT also set `OPENAI_MODELS`.
3. Embeddings need the key that matches `EMBEDDING_PROVIDER`.
4. Optional: `VITE_SHOW_DEMO_LOGIN=true` to show the demo account on the login page (rebuild the frontend afterwards).

```powershell
docker compose up -d --build
```

| Service | URL (default ports) |
| --- | --- |
| Web app | <http://localhost:3000> |
| API docs (Swagger) | <http://localhost:8000/docs> |
| Health | <http://localhost:8000/health> |
| PostgreSQL | `localhost:5433` · db `ragdb` · user `raguser` · password from `.env` |

Then open the web app, **Register** (the first account becomes admin), upload a PDF on the **Documents** page, wait for `indexed`, and ask a question on the **Chat** page.

> Ports are configurable (`FRONTEND_PORT`, `BACKEND_PORT`, `DB_PORT`). After editing `.env` recreate the backend (`docker compose up -d --force-recreate backend`); a plain restart does not reload it. Changes to `VITE_*` variables need a frontend rebuild (`docker compose up -d --build frontend`).

### Keys from Windows environment variables (recommended for development)

```powershell
setx GEMINI_API_KEY "your-key"
```

Compose reads the shell environment before `.env`. `setx` only affects terminals opened afterwards.

### 🔑 Demo credentials

| Field | Value |
| --- | --- |
| Email | `demo@example.com` |
| Password | `demo1234` |

On the deployed demo this account is an **admin** because it was the first account created there.

---

## ⚙️ Configuration

All settings are read from environment variables or `.env` (`backend/app/config.py`). Secrets never go in the repository.

### Application and security

| Variable | Default | Purpose |
| --- | --- | --- |
| `ENVIRONMENT` | `development` | `development`, `production` or `test`. |
| `DATABASE_URL` | `postgresql+psycopg://raguser:ragpass@localhost:5432/ragdb` | SQLAlchemy URL. `postgresql://` is converted to `postgresql+psycopg://` automatically. |
| `JWT_SECRET` | `change-me` | Signing key for tokens. **Must be changed** outside local development. |
| `JWT_ALGORITHM` | `HS256` | JWT algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Token lifetime. |
| `CORS_ORIGINS` | localhost origins | Comma-separated allowed origins. `https://*.onrender.com` is always allowed by regex. Add your SPA origin in other hosts. |
| `UPLOAD_DIR` | `uploads` | Where uploaded PDFs are stored. |
| `MAX_UPLOAD_MB` | `20` | Maximum size per file. |
| `MAX_FILES_PER_UPLOAD` | `10` | Maximum files per request. |

### AI providers

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` · `ANTHROPIC_API_KEY` · `OPENAI_API_KEY` · `VOYAGE_API_KEY` | empty | Provider keys. A chat provider is offered only if its key is set. |
| `GEMINI_MODELS` | `gemini-3.5-flash-lite,gemini-3.5-flash` | Chat models offered for Gemini (first is the default). |
| `CLAUDE_MODELS` | `claude-opus-5-5,claude-sonnet-5-5,claude-haiku-5-5` | Chat models offered for Claude. |
| `OPENAI_MODELS` | empty | Chat models offered for ChatGPT. No default is assumed. |
| `DEFAULT_LLM_PROVIDER` | `gemini` | Provider pre-selected in the UI. |
| `CLAUDE_EFFORT` | `high` | Claude reasoning effort: `low`, `medium`, `high`, `xhigh` or `max`. |
| `GENERATION_MAX_OUTPUT_TOKENS` | `2048` | Maximum answer length. |

### Embeddings (fixed per installation)

| Variable | Default | Purpose |
| --- | --- | --- |
| `EMBEDDING_PROVIDER` | `gemini` | `gemini`, `openai` or `voyage`. |
| `EMBEDDING_MODEL` | `gemini-embedding-001` | Embedding model. |
| `EMBEDDING_DIM` | `768` | Vector size. The pgvector column is created with this size. |
| `EMBEDDING_BATCH_SIZE` | `32` | Chunks per embedding call. |

> **Changing `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL` or `EMBEDDING_DIM` requires re-indexing.** Documents are flagged `needs_reindex` and the Documents page offers "Re-index now". Claude has no embeddings API, so use Voyage AI for Claude-based setups.

### Chunking and retrieval

| Variable | Default | Purpose |
| --- | --- | --- |
| `CHUNK_SIZE` | `1000` | Characters per chunk. |
| `CHUNK_OVERLAP` | `200` | Overlap between consecutive chunks. |
| `RETRIEVAL_TOP_K` | `5` | Chunks returned per search. |
| `RETRIEVAL_SCORE_THRESHOLD` | `0.25` | Minimum cosine similarity. |
| `MAX_CONTEXT_CHARS` | `8000` | Context budget sent to the model. |
| `RAG_MAX_RETRIEVAL_ATTEMPTS` | `2` | `1` disables the reformulated retry. |
| `MAX_HISTORY_MESSAGES` | `10` | Previous messages included in each question. |

### Frontend (build time)

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_URL` | `/api` | Base URL of the API. The default works behind nginx; set the full API URL when the SPA is hosted separately. |
| `VITE_SHOW_DEMO_LOGIN` | `false` | `true` shows the demo box and pre-fills the login form. Vite inlines it at build time. |

---

## 🔌 API

Interactive documentation is at `/docs` (Swagger UI). All routes except `/health`, `/auth/register` and `/auth/login` require `Authorization: Bearer <token>`.

| Method | Route | Access | Purpose |
| --- | --- | --- | --- |
| `GET` | `/health` | public | Checks the API and the database; reports pgvector. |
| `POST` | `/auth/register` | public | Creates a user. The first user is admin. |
| `POST` | `/auth/login` | public | OAuth2 password form (`username` = email). Returns a JWT and the user. |
| `GET` | `/auth/me` | user | Current user. |
| `GET` | `/auth/users` | admin | Lists users. |
| `PATCH` | `/auth/users/{id}/role` | admin | Changes a user's role. |
| `POST` | `/documents` | admin | Uploads PDFs (multipart); returns `202` and starts indexing. |
| `GET` | `/documents` | user | Lists documents and their status. |
| `GET` | `/documents/{id}` | user | Document detail. |
| `GET` | `/documents/{id}/chunks` | user | Chunks of a document. |
| `POST` | `/documents/{id}/reindex` | admin | Re-indexes one document. |
| `POST` | `/documents/reindex-all?only_stale=true` | admin | Re-indexes stale documents (or all). |
| `DELETE` | `/documents/{id}` | admin | Deletes the document and its chunks. |
| `GET` | `/chat/models` | user | Providers and models available (only those with a key). |
| `POST` | `/chat/ask` | user | Asks a question; returns the answer, citations and session. |
| `GET` | `/chat/sessions` | user | Lists the user's sessions. |
| `GET` / `PATCH` / `DELETE` | `/chat/sessions/{id}` | user | Reads, renames or deletes a session. |

---

## 🧪 Testing

```powershell
docker compose exec backend pytest -q
```

Tests replace every AI call with fakes (`generate_fn`, `embed_fn`, patched `retrieve_chunks`), so no API key or network access is needed. Suites: `test_auth`, `test_documents`, `test_chat`, `test_providers`, `test_rag`.

---

## ☁️ Deployment

### Azure (portfolio demo)

| Part | Azure resource | Notes |
| --- | --- | --- |
| API | App Service `MultiDocsApi` (Linux, Python 3.12) | Code deployment (no containers). Startup command: `gunicorn -w 2 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000 app.main:app`. |
| Database | Neon PostgreSQL (free plan, pgvector) | Connection string in the App Service `DATABASE_URL` setting. |
| Web | Static Web App (Free) | Built from `frontend/` with `VITE_API_URL` and `VITE_SHOW_DEMO_LOGIN` in the workflow `env:` block. |

Workflows in `.github/workflows/`:

| Workflow | Trigger | Purpose |
| --- | --- | --- |
| `deploy-backend.yml` | push to `main` (changes in `backend/`) or manual | Deploys `backend/` to App Service with the publish profile. |
| `azure-static-web-apps-*.yml` | push to `main` | Builds `frontend/` (output `dist`) and deploys it to the Static Web App. |

Required GitHub secrets: `AZURE_WEBAPP_PUBLISH_PROFILE` and `AZURE_STATIC_WEB_APPS_API_TOKEN_*`.

Required App Service settings: `SCM_DO_BUILD_DURING_DEPLOYMENT=true` (installs `requirements.txt` on deploy), `DATABASE_URL`, `JWT_SECRET`, `ENVIRONMENT=production`, `CORS_ORIGINS` (the Static Web App origin), and the provider keys.

### Render

`render.yaml` defines the database, backend (Docker) and static frontend. Push the repository, create a Blueprint, enter the API keys in the Render dashboard (`sync: false`), and set `VITE_API_URL` to the backend URL.

---

## 🛠️ Troubleshooting

See the full guide in [docs/Technical_Manual.md](docs/Technical_Manual.md#4-troubleshooting). The most common issues:

| Symptom | Cause | Fix |
| --- | --- | --- |
| `port is already allocated` on 5433 | Containers from an older Compose project still running. | `docker compose -p <old-project> down`, then start again. |
| Backend exits with `failed to resolve host 'db'` | Backend started before the database was ready. | `docker compose up -d` again once `db` is healthy. |
| Changes to `.env` are ignored | The backend was not recreated. | `docker compose up -d --force-recreate backend`. |
| Chat selector shows no provider | Its API key is empty. | Set the key in `.env` and recreate the backend. |
| Documents stuck in `processing` | The backend stopped during indexing. | Restart the backend; the document is marked `failed`, then re-index it. |
| Azure returns the default 404 page | The startup command or the dependencies are missing. | Check the startup command and `SCM_DO_BUILD_DURING_DEPLOYMENT`, then redeploy. |
| Browser blocks API calls (CORS) | The SPA origin is missing from `CORS_ORIGINS`. | Add the origin and restart the App Service. |

---

## 📁 Project structure

```
multi-docs-ia-search/
├─ .github/workflows/          # Azure deploy workflows (API and Static Web App)
├─ backend/
│  ├─ app/
│  │  ├─ main.py               # FastAPI app, CORS, /health, lifespan (init_db)
│  │  ├─ config.py             # Settings (pydantic-settings)
│  │  ├─ db.py · models.py · schemas.py · security.py · deps.py
│  │  ├─ routers/              # auth.py · documents.py · chat.py
│  │  ├─ services/             # ingestion · retrieval · rag · rag_graph · llm · embeddings
│  │  └─ providers/            # llm/ (gemini, claude, openai) · embeddings/ (gemini, openai, voyage)
│  ├─ tests/                   # pytest suites (fakes, no network)
│  ├─ Dockerfile · requirements.txt
├─ frontend/
│  ├─ src/                     # pages/ (Login, Documents, Chat) · components/ · context/ · api.js
│  ├─ public/staticwebapp.config.json   # SPA fallback for Azure Static Web Apps
│  ├─ nginx.conf · Dockerfile
├─ docs/Technical_Manual.md      # Technical manual
├─ specs/                      # Spec Kit feature specs
├─ .specify/                   # Spec Kit templates and constitution
├─ .claude/                    # Sub-agents and skills
├─ docker-compose.yml · render.yaml · .env.example
```

---

## 🧭 Spec-driven development

- `specs/001-multidocsiasearch-base/` holds the spec, plan and tasks.
- `.specify/memory/constitution.md` holds the project principles (GitHub Spec Kit).
- `.claude/agents/` and `.claude/skills/` hold the sub-agents and workflows used to build the project. See [CLAUDE.md](CLAUDE.md).

---

## 📝 Conventions

1. Model names come from settings, never hard-coded in logic.
2. Tests never call real AI APIs.
3. Secrets only in `.env` (git-ignored) or in the hosting platform's settings.
4. Admin-only actions: upload, delete and re-index documents.
