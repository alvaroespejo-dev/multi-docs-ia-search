# Technical Manual — MultiDocsIASearch

Technical reference for the project: architecture, configuration, requirements and troubleshooting. For an overview and a quick start, see the [README](../README.md).

**Contents**

1. [System architecture](#1-system-architecture)
2. [Configuration](#2-configuration)
3. [Technical requirements](#3-technical-requirements)
4. [Troubleshooting](#4-troubleshooting)
5. [Routine operations](#5-routine-operations)

---

## 1. System architecture

### 1.1 Overview

MultiDocsIASearch is a RAG (*Retrieval-Augmented Generation*) application. Users upload PDF documents; the system splits them into chunks, creates one vector per chunk and stores the vectors in PostgreSQL with the pgvector extension. When a question is asked, it retrieves the most similar chunks and asks the selected model (Gemini, Claude or ChatGPT) for an answer based only on that context, with citations to the document and page.

### 1.2 Components

| Component | Technology | Path | Role |
| --- | --- | --- | --- |
| SPA | React 19, Vite 8, React Router 7 | `frontend/` | Login, Documents (admin) and Chat. |
| API | FastAPI, Uvicorn, Python 3.12 | `backend/app/main.py` | REST endpoints, JWT authentication, CORS, `/health`. |
| Routers | FastAPI `APIRouter` | `backend/app/routers/` | `auth.py`, `documents.py`, `chat.py`. |
| Services | Python | `backend/app/services/` | Ingestion, retrieval, RAG graph, LLM and embeddings facades. |
| Providers | Google, Anthropic, OpenAI and Voyage SDKs | `backend/app/providers/` | Chat and embedding model adapters, with retries and error mapping. |
| Database | PostgreSQL 16 + pgvector | — | Users, documents, vector chunks, sessions and messages. |
| Proxy (local) | nginx | `frontend/nginx.conf` | Serves the SPA and forwards `/api` to the backend in Docker Compose. |

### 1.3 Component diagram

```mermaid
flowchart LR
    U[Browser] -->|HTTPS| FE[React SPA]
    FE -->|/api or VITE_API_URL<br/>Bearer JWT| API[FastAPI]
    API --> DB[(PostgreSQL 16<br/>+ pgvector)]
    API -->|BackgroundTask| ING[Ingestion<br/>pypdf + splitter]
    ING -->|embed_documents| EMB[Embeddings]
    ING --> DB
    API -->|LangGraph| RAG[RAG graph]
    RAG -->|vector search| DB
    RAG -->|generate| LLM[Chat models]
```

### 1.4 Data model

| Table | Model | Relevant fields |
| --- | --- | --- |
| `users` | `User` | `id`, `email` (unique), `password_hash`, `role` (`admin` · `member`), `created_at`. |
| `documents` | `Document` | `id`, `filename`, `file_path`, `size_bytes`, `page_count`, `status` (`uploaded` · `processing` · `indexed` · `failed`), `error` (message if it fails), `embedding_model` (`provider:model:dim` signature used at indexing time), `uploaded_by`, `created_at`. |
| `document_chunks` | `DocumentChunk` | `document_id` (FK, `ON DELETE CASCADE`), `chunk_index`, `page_number`, `text`, `embedding` column (`vector(EMBEDDING_DIM)`). |
| `chat_sessions` | `ChatSession` | A user's session, with a title. |
| `chat_messages` | `ChatMessage` | Messages of a session (`ON DELETE CASCADE`), with citations. |

On startup, `init_db()` runs `CREATE EXTENSION IF NOT EXISTS vector`, creates any missing tables and, if `EMBEDDING_DIM` differs from the existing column, empties `document_chunks` and resizes the column. Documents stay listed and are flagged for re-indexing.

### 1.5 Authentication and authorization

- `POST /auth/login` takes an OAuth2 form (`username` = email, `password`) and returns an HS256 JWT with `sub` (user id) and `role`.
- The frontend stores the token in `localStorage` and sends it as `Authorization: Bearer`.
- Passwords are stored with bcrypt. bcrypt only uses 72 bytes, so the API rejects longer passwords.
- **The first registered user is `admin`**; the rest are `member`.
- Only `admin` can upload, re-index and delete documents, list users and change roles (`require_admin`).

### 1.6 Document ingestion flow

1. `POST /documents` (admin, multipart, up to `MAX_FILES_PER_UPLOAD` files of `MAX_UPLOAD_MB` each) stores the files in `UPLOAD_DIR`, creates the records with status `uploaded` and returns `202 Accepted`.
2. `ingest_document()` runs as a background task with its own database session:
   - Sets the document to `processing`.
   - Extracts the text of each page with `pypdf` (`extract_pages`).
   - Splits the text with `RecursiveCharacterTextSplitter` (`chunk_size`, `chunk_overlap`) (`chunk_pages`).
   - Creates the embeddings in batches of `EMBEDDING_BATCH_SIZE` and saves them.
   - Sets the document to `indexed`, stores the embedding signature and the page and chunk counts; if anything fails, sets it to `failed`.
3. On startup, `recover_stuck_documents()` sets documents left in `processing` by a server crash to `failed`.
4. `DELETE /documents/{id}` returns `409` if the document is still processing; otherwise it deletes the record (chunks are removed by `ON DELETE CASCADE`) and the file.

**Re-indexing.** `POST /documents/{id}/reindex` and `POST /documents/reindex-all?only_stale=true` run ingestion again. A document is **stale** if it is not `indexed` or if its embedding signature does not match the current configuration. The `needs_reindex` field in the API response reflects that state.

### 1.7 Question flow (RAG graph)

`POST /chat/ask` takes the question, the session and, optionally, `provider` and `model`. The backend loads the last `MAX_HISTORY_MESSAGES` messages and runs the LangGraph graph defined in `services/rag_graph.py`:

```mermaid
flowchart TD
    S([START]) --> C[classify]
    C -->|greeting or small talk| ST[small_talk] --> E([END])
    C -->|document question| RW[rewrite]
    RW --> R[retrieve]
    R -->|chunks found| G[generate]
    R -->|no chunks and attempts left| RF[reformulate] --> R
    R -->|no chunks and no attempts left| NC[no_context] --> E
    G --> V[validate] --> E
```

| Node | Function |
| --- | --- |
| `classify` | Detects greetings and small talk with no document content (`_is_conversational`). |
| `small_talk` | Answers without retrieving documents. |
| `rewrite` | Rewrites follow-up questions as a self-contained query, using the history. |
| `retrieve` | Cosine-similarity search in pgvector: up to `RETRIEVAL_TOP_K` chunks with similarity ≥ `RETRIEVAL_SCORE_THRESHOLD`. |
| `reformulate` | Generates one alternative query (a single line) when nothing is found. |
| `no_context` | Answers that the documents contain no relevant information. |
| `generate` | Generates the answer from the retrieved context only (limited by `MAX_CONTEXT_CHARS`) and `GENERATION_MAX_OUTPUT_TOKENS`. |
| `validate` | Removes citations that do not match retrieved chunks (`_clean_dangling_citations`). |

### 1.8 AI providers

| Type | Interface | Implementations | Notes |
| --- | --- | --- | --- |
| Chat | `providers/llm/base.py` | `gemini_llm.py`, `claude_llm.py`, `openai_llm.py` | A provider appears in `GET /chat/models` only if its key is set. Models come from `GEMINI_MODELS`, `CLAUDE_MODELS` and `OPENAI_MODELS`. |
| Embeddings | `providers/embeddings/base.py` | `gemini_emb.py`, `openai_emb.py`, `voyage_emb.py` | One active provider, chosen with `EMBEDDING_PROVIDER`. Claude has no embeddings API; Voyage is Anthropic's recommendation. |

Provider errors are translated to internal errors in `providers/errors.py`, and `providers/retry.py` retries transient failures.

### 1.9 Frontend

| Route | Page | Access |
| --- | --- | --- |
| `/login` | `LoginPage` | Public. Registration and sign-in. With `VITE_SHOW_DEMO_LOGIN=true`, shows the demo account and pre-fills the fields. |
| `/documents` | `DocumentsPage` | Authenticated (write actions are admin only). |
| `/chat` | `ChatPage` | Authenticated. Provider and model selector, sessions and citations. |
| `*` | — | Redirects to `/chat`. |

`src/api.js` centralizes HTTP calls and uses `VITE_API_URL` (default `/api`). `ProtectedRoute` guards private routes.

### 1.10 Deployments

| Environment | Database | API | Web | How it is deployed |
| --- | --- | --- | --- | --- |
| Local | `db` container (pgvector/pgvector:pg16) | `backend` container (Python 3.12-slim) | `frontend` container (nginx) | `docker compose up -d --build` |
| Azure (demo) | Neon PostgreSQL (free plan) | App Service `MultiDocsApi`, Linux, Python 3.12, no container | Static Web App (free plan) | GitHub Actions on push to `main` |
| Render | Render PostgreSQL | Docker Web Service | Static Site | Blueprint from `render.yaml` |

**Azure App Service.** It uses the Python runtime on Linux. For Python 3.13 or earlier, a startup command is required:

```
gunicorn -w 2 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000 app.main:app
```

The application is deployed from `backend/` (the deployment root contains `requirements.txt` and the `app` package). With `SCM_DO_BUILD_DURING_DEPLOYMENT=true`, Oryx installs the dependencies during deployment.

**Azure Static Web Apps.** Builds `frontend/` (`app_location: ./frontend`, `output_location: dist`). `frontend/public/staticwebapp.config.json` rewrites SPA routes to `/index.html`. The `VITE_*` variables are passed in the `env:` block of the build step in the workflow.

### 1.11 Folder structure

```
backend/app/        main · config · db · models · schemas · security · deps
backend/app/routers/      auth · documents · chat
backend/app/services/     ingestion · retrieval · rag · rag_graph · llm · embeddings
backend/app/providers/    llm/ · embeddings/ · errors · retry
backend/tests/            pytest (no network)
frontend/src/             pages/ · components/ · context/ · api.js · App.jsx
frontend/public/          staticwebapp.config.json
.github/workflows/        deploy-backend.yml · azure-static-web-apps-*.yml
specs/ · .specify/ · .claude/
```

---

## 2. Configuration

Settings are read in `backend/app/config.py` (`pydantic-settings`), from environment variables or from `.env` at the root. In Docker Compose, `env_file: .env` loads the file into the backend container, and shell variables take precedence over `.env`.

### 2.1 Backend variables

| Variable | Default | Required in production | Description |
| --- | --- | --- | --- |
| `ENVIRONMENT` | `development` | Yes (`production`) | Runtime environment. |
| `DATABASE_URL` | `postgresql+psycopg://raguser:ragpass@localhost:5432/ragdb` | Yes | PostgreSQL URL. `postgresql://` is converted to `postgresql+psycopg://` in `db.py`. For Neon, add `?sslmode=require`. |
| `JWT_SECRET` | `change-me` | **Yes** | JWT signing key. Generate with `secrets.token_hex(32)`. |
| `JWT_ALGORITHM` | `HS256` | No | JWT algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | No | Token lifetime. |
| `CORS_ORIGINS` | localhost origins | Yes (if the SPA is on another domain) | Comma-separated list. It must include the SPA origin. |
| `UPLOAD_DIR` | `uploads` | No | Folder for uploaded PDFs. Must be persistent in production. |
| `MAX_UPLOAD_MB` | `20` | No | Maximum size per file. |
| `MAX_FILES_PER_UPLOAD` | `10` | No | Maximum files per request. |
| `GEMINI_API_KEY` | empty | Depends on provider | Google AI key (chat and/or embeddings). |
| `ANTHROPIC_API_KEY` | empty | Depends on provider | Anthropic key (chat). |
| `OPENAI_API_KEY` | empty | Depends on provider | OpenAI key (chat and/or embeddings). |
| `VOYAGE_API_KEY` | empty | Depends on provider | Voyage AI key (embeddings). |
| `GEMINI_MODELS` | `gemini-3.5-flash-lite,gemini-3.5-flash` | No | Gemini chat models; the first one is the default. |
| `CLAUDE_MODELS` | `claude-opus-5-5,claude-sonnet-5-5,claude-haiku-5-5` | No | Claude chat models. |
| `OPENAI_MODELS` | empty | Yes, if ChatGPT is used | OpenAI chat models. No default. |
| `DEFAULT_LLM_PROVIDER` | `gemini` | No | Pre-selected provider. |
| `CLAUDE_EFFORT` | `high` | No | Claude reasoning effort: `low`, `medium`, `high`, `xhigh`, `max`. |
| `GENERATION_MAX_OUTPUT_TOKENS` | `2048` | No | Maximum answer length. |
| `EMBEDDING_PROVIDER` | `gemini` | No | `gemini`, `openai` or `voyage`. |
| `EMBEDDING_MODEL` | `gemini-embedding-001` | No | Embedding model. |
| `EMBEDDING_DIM` | `768` | No | Vector size. Must match the model. |
| `EMBEDDING_BATCH_SIZE` | `32` | No | Chunks per embedding call. |
| `CHUNK_SIZE` | `1000` | No | Characters per chunk. |
| `CHUNK_OVERLAP` | `200` | No | Overlap between chunks. |
| `RETRIEVAL_TOP_K` | `5` | No | Chunks returned per search. |
| `RETRIEVAL_SCORE_THRESHOLD` | `0.25` | No | Minimum cosine similarity. |
| `MAX_CONTEXT_CHARS` | `8000` | No | Context budget sent to the model. |
| `RAG_MAX_RETRIEVAL_ATTEMPTS` | `2` | No | `1` disables the reformulated retry. |
| `MAX_HISTORY_MESSAGES` | `10` | No | Previous messages included in each question. |

> **Embedding rule:** `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL` and `EMBEDDING_DIM` define the vector space of the installation. Changing them requires re-indexing all documents. If `EMBEDDING_DIM` changes, `init_db()` empties the chunks on startup.

### 2.2 Docker Compose variables

| Variable | Default | Use |
| --- | --- | --- |
| `POSTGRES_USER` · `POSTGRES_PASSWORD` · `POSTGRES_DB` | `raguser` · `ragpass` · `ragdb` | Credentials for the `db` container. |
| `DB_PORT` | `5433` | Host port for PostgreSQL (5433 avoids clashing with a local PostgreSQL on 5432). |
| `BACKEND_PORT` | `8000` | Host port for the API. |
| `FRONTEND_PORT` | `3000` | Host port for the web app. |
| `VITE_SHOW_DEMO_LOGIN` | `false` | Passed as a build argument to the frontend (`docker-compose.yml`). |
| `BACKEND_COMMAND` | `uvicorn app.main:app --host 0.0.0.0 --port 8000` | Backend start command in Compose. |

### 2.3 Frontend variables (build time)

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_URL` | `/api` | Base URL of the API. With nginx in Docker, `/api` is forwarded to the backend. On Azure or Render, set the full API URL. |
| `VITE_SHOW_DEMO_LOGIN` | `false` | `true` shows the demo box and pre-fills the login form. Vite embeds it in the bundle, so the SPA must be rebuilt to change it. |

> `VITE_*` variables are not secrets: they are visible in the published JavaScript. Never put API keys in them.

### 2.4 Configuration per environment

**Local (Docker Compose)**

1. `Copy-Item .env.example .env`
2. Set `JWT_SECRET` and at least one provider key.
3. `docker compose up -d --build`
4. After changing `.env`: `docker compose up -d --force-recreate backend`.
5. After changing `VITE_*`: `docker compose up -d --build frontend`.

**Azure App Service (API)**

| Setting | Value |
| --- | --- |
| Stack | Python 3.12 (Linux) |
| Startup command | `gunicorn -w 2 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000 app.main:app` |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` |
| `ENVIRONMENT` | `production` |
| `DATABASE_URL` | PostgreSQL connection string (with `sslmode=require` on Neon) |
| `JWT_SECRET` | New random value |
| `CORS_ORIGINS` | `https://<your-static-web-app>.azurestaticapps.net` |
| Provider keys and models | According to the providers you use |

**Azure Static Web Apps (SPA)**

| Setting | Value |
| --- | --- |
| `app_location` | `./frontend` |
| `api_location` | empty |
| `output_location` | `dist` |
| `env:` of the build step | `VITE_API_URL` with the API URL and `VITE_SHOW_DEMO_LOGIN` |

**GitHub secrets**

| Secret | Source |
| --- | --- |
| `AZURE_WEBAPP_PUBLISH_PROFILE` | Azure Portal → App Service → *Get publish profile*. |
| `AZURE_STATIC_WEB_APPS_API_TOKEN_*` | Created when the Static Web App is linked to the repository. |

### 2.5 Configuration security

- `.env` is listed in `.gitignore`. `.env.example` only contains example values.
- Production secrets are stored in the platform configuration (App Service, Render), not in the repository.
- If a key is exposed, revoke it at the provider and generate a new one.
- `JWT_SECRET=change-me` is an example value and must not be used outside development.

---

## 3. Technical requirements

### 3.1 Development and local execution

| Requirement | Minimum version | Notes |
| --- | --- | --- |
| Docker Desktop | With Compose v2 | Recommended way to run the full stack. |
| At least one API key | Gemini, Anthropic or OpenAI | Without a key no chat provider appears. For embeddings, the key of the `EMBEDDING_PROVIDER` provider. |
| Python | 3.12 | Only if running outside Docker. |
| Node.js | 20 or later | Only to build or run the frontend outside Docker. |
| PostgreSQL | 16 with pgvector | Image `pgvector/pgvector:pg16`. |
| Free ports | 3000, 8000, 5433 | Configurable in `.env`. |

### 3.2 Backend dependencies (`backend/requirements.txt`)

| Package | Version | Use |
| --- | --- | --- |
| `fastapi` | 0.162.0 | API framework. |
| `uvicorn[standard]` | 0.54.0 | ASGI server for development and Docker. |
| `gunicorn` | 23.0.0 | Production server on Azure App Service (with Uvicorn workers). |
| `sqlalchemy` | 2.1.8 | ORM. |
| `psycopg[binary]` | 3.3.8 | PostgreSQL driver. |
| `pgvector` | 0.5.1 | `vector` type for SQLAlchemy. |
| `pydantic-settings` | 2.16.2 | Environment-based configuration. |
| `python-jose[cryptography]` | 3.5.0 | JWT. |
| `bcrypt` | 5.0.0 | Password hashing. |
| `python-multipart` | 0.0.33 | File uploads. |
| `email-validator` | 2.3.0 | Email validation. |
| `pypdf` | 7.0.0 | PDF text extraction. |
| `langchain-text-splitters` | 1.1.3 | Splitting text into chunks. |
| `langgraph` | 1.2.24 | RAG flow graph. |
| `google-genai` | 3.0.0 | Gemini (chat and embeddings). |
| `anthropic` | 2.15.0 | Claude (chat). |
| `openai` | 3.61.0 | ChatGPT (chat and embeddings). |
| `voyageai` | 0.2.4 | Voyage AI embeddings. |
| `httpx` | 0.28.1 | HTTP client. |
| `pytest` | 9.2.0 | Tests. |

Frontend package versions (`frontend/package.json`): `react` and `react-dom` 19, `react-router-dom` 7, `vite` 8, `@vitejs/plugin-react` 6, `oxlint` 1.

### 3.3 Network and platform requirements

- **Outbound internet access** to the AI provider APIs (`generativelanguage.googleapis.com`, `api.anthropic.com`, `api.openai.com`, `api.voyageai.com`).
- **Access to PostgreSQL** from the backend (port 5432 on Neon or Render; 5433 on the local host).
- **Disk space** for `UPLOAD_DIR` (original PDFs, up to 20 MB per file).
- **Memory:** the backend with 2 Gunicorn workers and the AI libraries needs an App Service plan with at least 1 GB of RAM; the free F1 plan may be tight.
- **Persistent storage:** on Linux App Service, `/home` persists across restarts. `UPLOAD_DIR` on Azure must point to `/home` or an Azure Files share, or uploaded PDFs are lost on redeployment.

### 3.4 Database requirements

- PostgreSQL 16 (or compatible) with the `vector` extension available.
- The user in `DATABASE_URL` must be able to run `CREATE EXTENSION` (the application does it at startup), or the extension must already exist.
- Neon: the free plan includes pgvector. Use `sslmode=require` in the connection string.

---

## 4. Troubleshooting

### 4.1 Local startup (Docker)

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Bind for 0.0.0.0:5433 failed: port is already allocated` | Containers from an older Compose project still use the port. | List them with `docker ps -a` and stop the old project: `docker compose -p <old-project> down`. Then `docker compose up -d`. |
| Backend exits with `failed to resolve host 'db'` | The backend started before the database was ready. | Wait until `db` is `healthy` (`docker compose ps`), then run `docker compose up -d`. |
| `/health` returns `503` with `database: disconnected` | Wrong credentials or host in `DATABASE_URL`, or the database is not ready. | Check `docker compose logs backend --tail 50` and `DATABASE_URL`. |
| Changes to `.env` have no effect | The backend was not recreated. | `docker compose up -d --force-recreate backend`. |
| Changes to `VITE_*` have no effect | Variables are embedded at build time. | `docker compose up -d --build frontend`. |
| `docker compose` does not see the shell variables | `setx` only affects new terminals. | Open a new PowerShell and run the command again. |
| Port 3000 or 8000 is already in use | Another local service. | Change `FRONTEND_PORT` or `BACKEND_PORT` in `.env` and recreate the service. |
| `docker compose` build fails on network or image pulls | No access to Docker Hub or package indexes. | Retry; check your connection and the Docker Desktop proxy settings. |

### 4.2 Authentication

| Symptom | Cause | Fix |
| --- | --- | --- |
| `401 Incorrect email or password` | Wrong credentials or the user does not exist. | Check the email (stored in lowercase) and the password. |
| `409 Email already registered` | An account with that email already exists. | Sign in instead of registering. |
| A new user cannot upload documents | The user is `member`; only `admin` can upload. | An admin must change the role with `PATCH /auth/users/{id}/role`. |
| `422` when registering | The password is shorter than 8 characters or longer than 72 bytes. | Use a password within the range. |
| Sessions expire too often | `ACCESS_TOKEN_EXPIRE_MINUTES` is too low. | Increase the value and restart the backend. |
| Changing `JWT_SECRET` signs everyone out | Existing tokens no longer validate. | Expected; users must sign in again. |

### 4.3 Documents

| Symptom | Cause | Fix |
| --- | --- | --- |
| Document is `failed` | Text extraction failed (scanned PDF without text, corrupt PDF) or embeddings failed (key or quota). | Check the backend logs. A scanned PDF needs OCR before upload. |
| Document stuck in `processing` | The server stopped during indexing. | Restart the backend: `recover_stuck_documents()` marks it `failed`. Then re-index it. |
| `409 Document is still processing` when deleting | Indexing is in progress. | Wait until it is `indexed` or `failed`, then try again. |
| `400` when uploading | No files were sent, more than `MAX_FILES_PER_UPLOAD` were sent, or a file is not a PDF. | Send only PDFs within the limits. |
| `413` when uploading | A file exceeds `MAX_UPLOAD_MB`. | Split the file or raise `MAX_UPLOAD_MB`. |
| Document flagged as stale (`needs_reindex`) | `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL` or `EMBEDDING_DIM` changed, or the document failed earlier. | Run `reindex-all?only_stale=true` from the Documents page (admin only). |
| No results after changing `EMBEDDING_DIM` | Chunks were emptied when the column was resized. | Re-index all documents. |
| "No information" or no citations for an indexed document | The question is outside the content, similarity is below `RETRIEVAL_SCORE_THRESHOLD`, or the PDF text was extracted badly. | Rephrase the question, check `GET /documents/{id}/chunks`, and lower the threshold if needed. |

### 4.4 Chat and AI providers

| Symptom | Cause | Fix |
| --- | --- | --- |
| The model selector shows no provider | No key is configured in the backend. | Set the key in `.env` (or on the platform) and recreate the backend. |
| ChatGPT does not appear even with a key | `OPENAI_MODELS` is empty. | Set at least one model in `OPENAI_MODELS`. |
| Provider authentication error (401/403) | Wrong, revoked or foreign key. | Generate a new key and update it. |
| Provider quota error or `429` | Usage limit reached. | Wait, switch model or upgrade the plan. `providers/retry.py` retries transient failures. |
| Embedding errors with Claude selected | Claude has no embeddings API. | Use Gemini, OpenAI or Voyage for `EMBEDDING_PROVIDER`; Claude is for chat only. |
| Very short answers | `GENERATION_MAX_OUTPUT_TOKENS` is too low. | Increase the value. |
| A follow-up question answers about another topic | The history is short or the rewrite missed the context. | Increase `MAX_HISTORY_MESSAGES`. |
| `POST /chat/ask` returns a model error | See the error message and the backend log. | Try another provider or model to isolate the problem. |

### 4.5 Frontend

| Symptom | Cause | Fix |
| --- | --- | --- |
| CORS error in the browser | The SPA origin is not in `CORS_ORIGINS`. | Add the origin (`https://…`) and restart the backend. On Azure, restart the App Service. |
| Calls go to `/api` on a separate deployment | `VITE_API_URL` was not set at build time. | Set `VITE_API_URL` to the full API URL and rebuild. |
| Reloading a route such as `/login` returns 404 | The SPA fallback is missing. | On Azure Static Web Apps, use `frontend/public/staticwebapp.config.json` with `navigationFallback`. On nginx, use `try_files` in `nginx.conf`. |
| The demo box does not appear | `VITE_SHOW_DEMO_LOGIN` is not `true` at build time. | Set it to `true` and rebuild the SPA. |
| Blank page after a deployment | Browser cache or an old bundle. | Reload with Ctrl+F5. |

### 4.6 Azure deployment

| Symptom | Cause | Fix |
| --- | --- | --- |
| The API URL shows the default **404 Not Found** page | The app did not start; Azure serves its sample page. | Check the startup command and that `SCM_DO_BUILD_DURING_DEPLOYMENT=true` is set; redeploy. |
| Logs show `ModuleNotFoundError: No module named 'uvicorn'` | Dependencies were not installed (the flag was added after the deployment). | Redeploy (`Deploy backend` → *Run workflow*) so Oryx installs `requirements.txt`. |
| `Error: class uri 'uvicorn.workers.UvicornWorker' invalid` | `uvicorn` is missing from the environment. | Same as the previous case. |
| `503 Service Unavailable` or `502` for a few minutes | The application is starting (the first install takes time). | Wait 1–2 minutes and retry. If it persists, download the logs. |
| Container logs: `Container exited with exit code 1` | The application failed on startup (variables, connection or import). | Download the logs: `az webapp log download -g <resource-group> -n <app> --log-file <zip>` and read the last traces. |
| The backend deployment does not trigger | The push did not change the `backend/` folder. | Run the workflow manually (`workflow_dispatch`). |
| Uploaded PDFs disappear after a redeployment | `UPLOAD_DIR` points to a non-persistent folder. | Use `/home/uploads` (or Azure Files) as `UPLOAD_DIR`. |
| `/health` returns `database: disconnected` | Wrong `DATABASE_URL`, or no `sslmode=require` on Neon. | Correct the connection string in App Settings. |
| `CREATE EXTENSION vector` fails | pgvector is not enabled on the server. | Enable it in the PostgreSQL provider (Neon includes it) and restart. |
| The web app loads but login fails with a network error | `VITE_API_URL` is wrong or the backend is not responding. | Check `https://<api>/health` and rebuild the SPA with the correct URL. |
| The Static Web App build fails | `dist` is missing or there is a build error. | Check `output_location: dist` and run `npm run build` locally. |

### 4.7 Quick diagnosis

```powershell
# Container status
docker compose ps

# Backend logs
docker compose logs backend --tail 50

# API health
curl http://localhost:8000/health

# Tests (no network)
docker compose exec backend pytest -q
```

For the deployed API: `GET https://<api>/health` must return `{"status":"ok","database":"connected","pgvector":true}`.

---

## 5. Routine operations

| Task | Procedure |
| --- | --- |
| Add a chat model | Add it to `GEMINI_MODELS`, `CLAUDE_MODELS` or `OPENAI_MODELS` and recreate the backend. |
| Change the embedding provider | Change `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` / `EMBEDDING_DIM`, recreate the backend and re-index all documents. See also the `reindex-documents` skill. |
| Create an admin user | The first registered user is admin. For other admins: `PATCH /auth/users/{id}/role` called by an admin. |
| Upload documents | Documents page (admin) or `POST /documents`. Wait until `indexed`. |
| Update the Azure deployment | `git push` to `main`. The workflows deploy the backend if `backend/` changed, and the SPA on every push. |
| Restart an Azure deployment | `az webapp restart -g <resource-group> -n <app>`. |
| Read Azure logs | `az webapp log download -g <resource-group> -n <app> --log-file <zip>`. |
| Add a feature | Follow the SDD flow in `CLAUDE.md`: spec in `specs/`, plan, tasks and the `implement-feature` skill. |
