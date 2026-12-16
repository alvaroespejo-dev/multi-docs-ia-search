# Tasks: Editable Chat Welcome Screen

**Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Data**: [data-model.md](data-model.md) | **Contract**: [contracts/chat-welcome-api.md](contracts/chat-welcome-api.md)
**Legend**: `[P]` can run in parallel | `[x]` done | `[USn]` user story from spec.md

## Phase 1: Setup
- [x] T001 [P] Create the packaged default welcome config `backend/app/data/chat_welcome_default.json` with the same values as `frontend/src/config/chatWelcome.json` (fields as in data-model.md, value object)

## Phase 2: Foundation (blocks all user stories)
- [x] T002 Add the `AppSetting` model for table `app_settings` (`key` PK, `value` JSON, `updated_at`) in `backend/app/models.py` (data-model.md, Table `app_settings`)
- [x] T003 [P] Add `ChatWelcomeIn` (validated, with the limits in data-model.md, Value object fields and Validation rules) and `ChatWelcomeOut` (adds `updated_at`) in `backend/app/schemas.py`
- [x] T004 Implement `load_or_seed(db)`, `save(db, data)` and `read_valid(db)` in `backend/app/services/chat_welcome.py`: read `chat_welcome` row, validate it against `ChatWelcomeIn`, return the default and log a warning if invalid or missing; `save` upserts the single row and sets `updated_at` (data-model.md, Read rules)
- [x] T005 Call the seed helper at the end of `init_db()` in `backend/app/db.py` so a missing row is inserted with the default, and an existing row is never overwritten (plan.md, Backend Changes)

## Phase 3: US1 - Members see the configured welcome screen (P1)
**Goal**: any signed-in user reads the stored configuration.
**Independent test**: sign in as a member, `GET /settings/chat-welcome` returns the stored values; chat page shows them.

- [x] T006 [US1] Create router `backend/app/routers/settings.py` with `GET /settings/chat-welcome` using `get_current_user` and `read_valid` (contracts/chat-welcome-api.md, GET)
- [x] T007 [US1] Register the settings router in `backend/app/main.py`
- [x] T008 [P] [US1] Add `getChatWelcome()` in `frontend/src/api.js` calling `GET /settings/chat-welcome` with the auth header
- [x] T009 [US1] Load the configuration on mount in `frontend/src/pages/ChatPage.jsx`, initialised from `frontend/src/config/chatWelcome.json`, and render badge, title, description and suggestions from state (spec.md, US1 acceptance 1-3)
- [x] T010 [P] [US1] Create `backend/tests/test_chat_welcome.py` with tests: seeding inserts default when missing and does not overwrite an existing row; GET returns stored values for a member (SQLite in-memory like `backend/tests/test_auth.py`; no network)

## Phase 4: US2 - Admin edits the welcome screen (P1)
**Goal**: an admin changes the four values and saves; members cannot.
**Independent test**: admin PUT -> 200 and next GET returns new values; member PUT -> 403.

- [x] T011 [US2] Add `PUT /settings/chat-welcome` in `backend/app/routers/settings.py` guarded by `require_admin`, validating with `ChatWelcomeIn` and returning `ChatWelcomeOut` (contracts/chat-welcome-api.md, PUT)
- [x] T012 [P] [US2] Add `updateChatWelcome(body)` in `frontend/src/api.js` calling `PUT /settings/chat-welcome`, returning the server `detail` on 403 or 422
- [x] T013 [US2] Create `frontend/src/components/ChatWelcomeEditor.jsx`: modal form pre-filled with current values, client checks mirroring data-model.md limits (badge 1-40, title 1-120, description 1-500, 1-6 suggestions of 1-200 each, blanks rejected), saves via `updateChatWelcome`, shows server errors
- [x] T014 [US2] In `frontend/src/pages/ChatPage.jsx`, show an "Edit welcome screen" button on the welcome screen only when `user.role === "admin"` (user from `frontend/src/context/AuthContext.jsx`), opening `ChatWelcomeEditor`; after save, replace the displayed config with the saved values
- [x] T015 [P] [US2] Add tests in `backend/tests/test_chat_welcome.py`: member PUT -> 403; admin PUT -> 200 then GET returns new values; 422 for empty title, empty description, 0 or 7 suggestions, blank suggestion, over-long badge/title/description/question (nothing stored)

## Phase 5: US3 - Safe fallback when settings are unavailable (P2)
**Goal**: the chat keeps working with default text if the read fails or the stored value is bad.
**Independent test**: make the GET fail or store malformed JSON; chat page shows default text and still asks questions.

- [x] T016 [US3] In `frontend/src/pages/ChatPage.jsx`, keep the bundled default when `getChatWelcome()` rejects or returns non-OK; do not block the page or show an error banner for this read
- [x] T017 [P] [US3] Add tests in `backend/tests/test_chat_welcome.py`: stored value that fails validation -> `read_valid` returns the default and logs a warning; GET returns the default with `updated_at` null when never saved

## Phase 6: US4 - Text is shown safely (P2)
**Goal**: configured text never runs as markup.
**Independent test**: save `<b>x</b><img src=x onerror=alert(1)>`; the page shows it literally.

- [x] T018 [US4] Verify `frontend/src/pages/ChatPage.jsx` and `frontend/src/components/ChatWelcomeEditor.jsx` render the four values only as React text nodes; no `dangerouslySetInnerHTML` anywhere in these files
- [x] T019 [P] [US4] Add test in `backend/tests/test_chat_welcome.py`: HTML-like text is stored and returned unchanged by the API (escaping is the frontend's job)

## Phase 7: Polish & cross-cutting
- [x] T020 [P] Add test in `backend/tests/test_chat_welcome.py` that `backend/app/data/chat_welcome_default.json` equals `frontend/src/config/chatWelcome.json` (keeps the two copies in step)
- [x] T021 Run the full backend suite `docker compose exec backend pytest -q` and fix failures (plan.md, Testing Strategy)
- [x] T022 Build the frontend image `docker compose build frontend` and confirm it compiles (quickstart.md, step 8)
- [ ] T023 Run the manual checks in `specs/002-chat-welcome-config/quickstart.md`, steps 2-7, and record results here

## Dependencies
- Phase 2 (T002-T005) blocks every story.
- US1 (Phase 3) before US2 (the editor reads and writes the same contract); US3 and US4 can follow US2.
- Within a phase, `[P]` tasks touch different files.

## Implementation strategy
- MVP = Phases 1-3 (members see the stored welcome screen). Admin editing (Phase 4) is the second increment.
- Deliver each phase as a working increment; run pytest after each backend phase.
