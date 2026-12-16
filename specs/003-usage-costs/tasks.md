# Tasks: Usage and Cost Tracking

**Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Data**: [data-model.md](data-model.md) | **Contract**: [contracts/usage-api.md](contracts/usage-api.md)
**Legend**: `[P]` can run in parallel | `[x]` done | `[USn]` user story from spec.md

## Phase 1: Setup
- [x] T001 [P] Add `MODEL_PRICES=` (empty) with a one-line JSON example in comments to `.env.example` (plan.md, Backend Changes)

## Phase 2: Foundation (blocks all user stories)
- [x] T002 Add `model_prices: str = ""` and `prices_for(provider, model)` (parses JSON once; malformed entries are skipped with a warning and yield no price) to `backend/app/config.py` (plan.md, Key Decisions: Prices in `.env`; data-model.md, Price entry and Validation rules)
- [x] T003 Add the `UsageEvent` model for table `usage_events` to `backend/app/models.py`; fields and constraints as in data-model.md, Table `usage_events`, including the indexes listed there
- [x] T004 Add `LLMResult` dataclass and default `generate_full(...)` (estimates tokens with `ceil(len/4)`, sets estimated) to `backend/app/providers/llm/base.py` (research.md, Token usage reported by each SDK)
- [x] T005 [P] Add `EmbedResult` dataclass (vectors and `total_tokens` or None) and update the abstract `embed_batch` contract in `backend/app/providers/embeddings/base.py`
- [x] T006 Create `backend/app/services/usage.py` with `usage_scope(user_id, user_email, session_id)` context manager (contextvars), `record(kind, provider, model, input_tokens, output_tokens, estimated)` that computes `cost_usd` from `prices_for` and writes a `UsageEvent` row, and the cost formula from data-model.md, Validation rules

## Phase 3: US1 - Admin sees usage and cost (P1)
**Goal**: admin reads totals and groups for a date range.
**Independent test**: `GET /usage/summary` as admin returns totals and groups; the Usage page shows them.

- [x] T007 [US1] Add schemas `UsageGroupOut` and `UsageSummaryOut` in `backend/app/schemas.py` matching contracts/usage-api.md, Response 200
- [x] T008 [US1] Create `backend/app/routers/usage.py` with `GET /usage/summary` (`from`, `to`, `group_by`; defaults and rules from contracts/usage-api.md, Query parameters and Rules), `require_admin`, SQL aggregation with `CAST(created_at AS DATE)` for day grouping (research.md, Day grouping)
- [x] T009 [US1] Register the usage router in `backend/app/main.py` (import with an alias, as done for `settings`)
- [x] T010 [P] [US1] Add `getUsageSummary({from, to, groupBy})` in `frontend/src/api.js`
- [x] T011 [US1] Create `frontend/src/pages/UsagePage.jsx`: date inputs defaulting to last 30 days, group selector (user, model, day), plain table with totals row first, note when `unpriced_calls > 0`; redirect members to `/chat` as in `frontend/src/pages/WelcomeSettingsPage.jsx`
- [x] T012 [US1] Add `/usage` route wrapped in `ProtectedRoute` and `AppLayout` in `frontend/src/App.jsx`
- [x] T013 [US1] Add an admin-only "Usage" link in `frontend/src/components/Navbar.jsx`
- [x] T014 [P] [US1] Add tests in `backend/tests/test_usage_api.py`: admin gets totals and groups for `model`, `user` and `day`; default range is 30 days; empty range returns zero totals and no groups

## Phase 4: US2 - Every AI call is recorded (P1)
**Goal**: each successful model or embedding call writes one event; failed calls write none.
**Independent test**: one question produces events for each model call made; a failing provider produces none.

- [x] T015 [US2] Make `generate(...)` in `backend/app/providers/llm/__init__.py` call `generate_full` on the chosen provider and call `usage.record` only after success; `generate` still returns `str`
- [x] T016 [P] [US2] Override `generate_full` in `backend/app/providers/llm/claude_llm.py` to read `response.usage.input_tokens` and `response.usage.output_tokens` (confirm field names in the SDK during implementation; research.md)
- [x] T017 [P] [US2] Override `generate_full` in `backend/app/providers/llm/openai_llm.py` to read `response.usage.prompt_tokens` and `response.usage.completion_tokens` (verified, research.md)
- [x] T018 [P] [US2] Override `generate_full` in `backend/app/providers/llm/gemini_llm.py` to read `response.usage_metadata.prompt_token_count` and `candidates_token_count` (verified, research.md)
- [x] T019 [US2] Make `backend/app/providers/embeddings/{gemini,openai,voyage}_emb.py` return `EmbedResult`; OpenAI reads `response.usage.prompt_tokens`, Voyage reads `total_tokens`, Gemini returns None (estimate)
- [x] T020 [US2] Record embedding calls in `backend/app/services/embeddings.py`: kind `query_embedding` for queries and `document_embedding` for documents; estimate when tokens are None
- [x] T021 [US2] Wrap `ask_question` in `backend/app/routers/chat.py` with `usage_scope(user.id, user.email, session.id)` so rewrite, small_talk, reformulate and chat calls carry user and session; set `kind` per call site
- [x] T022 [US2] Wrap document indexing in `backend/app/services/ingestion.py` with `usage_scope(None, None, None)` so indexing events have no user (contracts and data-model: user_id NULL)
- [x] T023 [P] [US2] Add tests in `backend/tests/test_usage.py`: fake client reports tokens and one event is recorded with them; provider without usage gets `estimated=true`; failed call writes nothing; events inside `usage_scope` carry user, email and session; indexing events have no user

## Phase 5: US3 - Prices are configured, not hard-coded (P2)
**Goal**: cost follows `MODEL_PRICES`; stored costs do not change when prices change.
**Independent test**: set a price, record a call, see cost; remove it, see `cost_usd` NULL.

- [x] T024 [US3] Verify `cost_usd` is computed at insert in `backend/app/services/usage.py` (never recomputed on read) and is `NULL` when `prices_for` returns None (data-model.md, Validation rules)
- [x] T025 [P] [US3] Add tests in `backend/tests/test_usage.py`: cost equals `(in*input + out*output)/1000000` rounded to 6 decimals; no price gives `NULL`; malformed `MODEL_PRICES` logs a warning and gives `NULL` for all models; changing the price after recording does not change the stored cost
- [x] T026 [P] [US3] Add a test in `backend/tests/test_usage_api.py`: unpriced rows count in `totals.unpriced_calls` and are excluded from `cost_usd` totals (contracts/usage-api.md, Response 200)

## Phase 6: US4 - Only admins see usage (P1)
**Goal**: non-admins cannot read usage through API or page.
**Independent test**: member gets 403 from the endpoint and is redirected from `/usage`.

- [x] T027 [US4] Confirm `GET /usage/summary` in `backend/app/routers/usage.py` depends on `require_admin` and that the Navbar link is rendered only for `user.role === "admin"` in `frontend/src/components/Navbar.jsx`
- [x] T028 [P] [US4] Add tests in `backend/tests/test_usage_api.py`: member receives 403; `from` after `to` gives 400; range over 366 days gives 400; unknown `group_by` gives 422

## Phase 7: Polish & cross-cutting
- [x] T029 Run `docker compose exec backend pytest -q` and confirm existing `test_providers.py`, `test_rag.py` and `test_chat.py` still pass unchanged (plan.md, Testing Strategy)
- [x] T030 Build the frontend image with `docker compose build frontend` (quickstart.md, step 7)
- [ ] T031 Run manual checks in `specs/003-usage-costs/quickstart.md`, steps 2-6, and record results here
- [ ] T032 [P] Document `MODEL_PRICES` in `README.md` next to the other settings

## Dependencies
- Phase 2 (T002-T006) blocks every story.
- US2 (Phase 4) needs T006 and T015; US1 needs T006-T008 to have data to show.
- US3 and US4 depend on US1 and US2.
- Within a phase, `[P]` tasks touch different files.

## Implementation strategy
- MVP = Phases 1-4 (calls are recorded and the endpoint returns totals). The Usage page (T010-T013) is the second increment within US1.
- Run pytest after each backend phase, not only at the end.
