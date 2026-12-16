# Implementation Plan: Usage and Cost Tracking

**Branch**: `003-usage-costs` | **Date**: 2026-12-16 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-usage-costs/spec.md`

## Summary

Record one usage event for every successful AI or embedding call, with tokens (reported by the provider, or
estimated when not reported) and a cost computed at write time from prices in `.env`. Expose an admin-only summary
endpoint with date range and grouping, and an admin-only Usage page with a plain table. No new packages, no real
AI calls in tests.

## Technical Context

**Language/Version**: Python 3.12 (backend), JavaScript / React 19 (frontend)

**Primary Dependencies**: FastAPI, SQLAlchemy 2.0, Pydantic (existing); provider SDKs already installed (anthropic, openai, google-genai, voyageai). No new packages.

**Storage**: PostgreSQL 16, new table `usage_events`

**Testing**: pytest in the backend container; SQLite in-memory for model/service/router tests; fake providers only

**Target Platform**: Docker Compose locally; Azure App Service in the demo deployment

**Project Type**: Web application (backend API + SPA)

**Performance Goals**: Recording adds one INSERT per AI call; summary query over one year of usage returns in under 1 second for up to 1 million rows

**Constraints**: Costs are estimates in USD; a price change never rewrites stored costs; admin-only reads; text in English

**Scale/Scope**: One table, one endpoint, one page, one settings variable

## Constitution Check

*GATE: checked before Phase 0 and re-checked after Phase 1.*

| Principle | Status | Note |
|---|---|---|
| I. Answers grounded in documents | Pass | Not affected; recording happens after generation. |
| II. Spec first | Pass | `spec.md` and checklist exist and pass. |
| III. Tests before done | Pass | Test plan below; fakes only. |
| IV. Interchangeable providers | Pass | Each adapter reports its own usage; the RAG graph is unchanged. Model names still come from settings. |
| V. Secrets only in `.env` | Pass | Prices are not secrets; they live in `.env` as the spec requires. |
| VI. Embeddings fixed per installation | Pass | Not affected. |
| VII. Simplicity | Pass | Reuses `require_admin`, `get_db`, `generate`/`embed` facades, the `app_settings` pattern is not needed (prices come from `.env`). No chart library. |

Gate result: **pass**, no complexity to justify.

## Key Decisions

| Decision | Rationale |
|---|---|
| Providers return usage through a new method `generate_full(...) -> LLMResult(text, input_tokens, output_tokens)`; `generate(...)` stays `-> str` and calls it | Keeps `rag_graph.py`, `rag.py` and all existing tests unchanged. |
| Base class provides a default `generate_full` that estimates tokens from text length | Any adapter without native usage still records events (flagged `estimated`). |
| Embedding providers return `EmbedResult(vectors, total_tokens | None)` from `embed_batch` | Only three adapters and `services/embeddings.py` change; `None` means estimate. |
| Recording happens in the facades (`app/providers/llm/__init__.py`, `app/services/embeddings.py`), after success | Failed calls write nothing (FR-004); every caller is covered without editing each call site. |
| Caller context (user, session, kind) is passed via a `contextvars` scope `usage_scope(user_id, user_email, session_id)` | The graph does not know the user; the chat router and ingestion set the scope once. |
| `kind` is set by the caller of the facade (`chat`, `rewrite`, `small_talk`, `reformulate`, `query_embedding`, `document_embedding`) through the scope or an argument | Lets the spec's kind list be tracked without changing graph signatures; new kinds need no migration (string column). |
| Prices in `.env` as `MODEL_PRICES` JSON: `{"claude:claude-opus-5-5": {"input": 5, "output": 25}}` (USD per 1M tokens) | Matches the spec; parsed once at startup; malformed value logs a warning and means "no prices". |
| Cost computed at insert, stored in `cost_usd`; `NULL` when no price | FR-006 and FR-007; history stable when prices change. |
| `user_id` nullable FK with `ON DELETE SET NULL` plus `user_email` snapshot | Spec edge case: deleted users keep their history under their last known email. |
| Summary aggregates in SQL; day grouping uses `CAST(created_at AS DATE)` in UTC | Works on PostgreSQL and SQLite (tests). |
| Range default last 30 days; max 366 days; `from` must not be after `to` | FR-009 and edge cases. |
| No Alembic; `Base.metadata.create_all` creates the new table | Matches project practice (see `db.py`). |

## Data Model Changes

- New table `usage_events` (see [data-model.md](data-model.md)).
- No changes to existing tables.

## API Changes

- `GET /usage/summary` - admin only. Contract in [contracts/usage-api.md](contracts/usage-api.md).

## Frontend Changes

- `frontend/src/api.js`: `getUsageSummary({from, to, groupBy})`.
- `frontend/src/pages/UsagePage.jsx` (new): range inputs (defaults last 30 days), group selector (user, model, day), plain table of groups plus a totals row, and a note when any call is unpriced. Admin-only; members are redirected to `/chat`, as in `WelcomeSettingsPage`.
- `frontend/src/components/Navbar.jsx`: "Usage" link visible only to admins.
- `frontend/src/App.jsx`: route `/usage` wrapped with `ProtectedRoute` and `AppLayout`.

## Backend Changes

- `backend/app/config.py`: `model_prices: str = ""` (JSON text from `MODEL_PRICES`), parsed by `prices_for(provider, model)`.
- `backend/app/models.py`: `UsageEvent` model.
- `backend/app/providers/llm/base.py`: `LLMResult` dataclass; `generate_full` default implementation.
- `backend/app/providers/llm/{claude,openai,gemini}_llm.py`: override `generate_full` to read SDK usage (see research.md).
- `backend/app/providers/embeddings/base.py`: `EmbedResult`; adapters return it.
- `backend/app/providers/embeddings/{gemini,openai,voyage}_emb.py`: report tokens when the SDK does.
- `backend/app/services/usage.py` (new): `usage_scope`, `record(...)`, cost calculation, price parsing.
- `backend/app/providers/llm/__init__.py`: `generate(...)` calls `generate_full` and records on success.
- `backend/app/services/embeddings.py`: records document and query embedding calls.
- `backend/app/routers/chat.py`: wraps `ask` in `usage_scope(user, session)`.
- `backend/app/services/ingestion.py`: wraps indexing in `usage_scope(None, None)` with kind `document_embedding`.
- `backend/app/routers/usage.py` (new): `GET /usage/summary`, `require_admin`.
- `backend/app/schemas.py`: `UsageGroupOut`, `UsageSummaryOut`.
- `backend/app/main.py`: include the usage router (import under an alias, as done for `settings`).
- `.env.example`: `MODEL_PRICES=` with a commented example.

## Project Structure

### Documentation (this feature)

```text
specs/003-usage-costs/
├── spec.md
├── plan.md                  # this file
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── usage-api.md
├── checklists/
│   └── requirements.md
└── tasks.md                 # created by /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── config.py                       # + model_prices, prices_for()
│   ├── models.py                       # + UsageEvent
│   ├── schemas.py                      # + usage schemas
│   ├── main.py                         # + usage router
│   ├── providers/
│   │   ├── llm/base.py                 # + LLMResult, generate_full
│   │   ├── llm/__init__.py             # generate() records usage
│   │   ├── llm/{claude,openai,gemini}_llm.py
│   │   ├── embeddings/base.py          # + EmbedResult
│   │   └── embeddings/{gemini,openai,voyage}_emb.py
│   ├── services/
│   │   ├── usage.py                    # new
│   │   ├── embeddings.py               # records embedding calls
│   │   └── ingestion.py                # usage_scope for indexing
│   └── routers/
│       ├── chat.py                     # usage_scope for questions
│       └── usage.py                    # new
└── tests/
    ├── test_usage.py                   # new
    └── test_usage_api.py               # new

frontend/src/
├── api.js                              # + getUsageSummary
├── App.jsx                             # + /usage route
├── components/Navbar.jsx               # + Usage link (admin)
└── pages/UsagePage.jsx                 # new
```

**Structure Decision**: Extend the current layout. New files only for the service, router, page and tests.

## Testing Strategy

No real AI or embedding calls. Fakes replace SDK clients.

- `backend/tests/test_usage.py` (SQLite in-memory):
  - A fake Claude/OpenAI/Gemini client that returns usage: one event is recorded with the reported tokens.
  - A provider without usage: tokens are estimated and `estimated=true`.
  - Cost with a configured price equals `(in*input + out*output)/1e6`.
  - No price: `cost_usd` is `NULL`.
  - Malformed `MODEL_PRICES`: warning logged, every cost `NULL`.
  - A failed call writes no event.
  - Events inside `usage_scope` get user, email and session; indexing events have no user.
- `backend/tests/test_usage_api.py`:
  - Member gets 403.
  - Admin gets totals and groups for `user`, `model`, `day`.
  - Default range is 30 days; `from > to` and ranges over 366 days are rejected with 400.
  - Unpriced rows count in `unpriced_calls` and not in `cost_usd` totals.
- Existing suite: `test_providers.py`, `test_rag.py` and `test_chat.py` must still pass unchanged.
- Frontend: `docker compose build frontend` and manual checks in [quickstart.md](quickstart.md).

## Complexity Tracking

No violations to justify.
