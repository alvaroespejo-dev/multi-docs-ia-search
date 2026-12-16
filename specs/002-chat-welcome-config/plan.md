# Implementation Plan: Editable Chat Welcome Screen

**Branch**: `002-chat-welcome-config` | **Date**: 2026-12-16 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-chat-welcome-config/spec.md`

## Summary

Move the chat welcome text (badge, title, description, suggested questions) from hardcoded frontend code into one
row of a new `app_settings` table. Any signed-in user reads it through `GET /settings/chat-welcome`; only admins
change it through `PUT /settings/chat-welcome`. The chat page loads it on mount, falls back to the bundled default
if the read fails, and shows an edit dialog to admins only. No new route, no new dependency, no AI calls.

## Technical Context

**Language/Version**: Python 3.12 (backend), JavaScript / React 19 (frontend)

**Primary Dependencies**: FastAPI, SQLAlchemy 2.0, Pydantic (via FastAPI), React 19, React Router 7 (existing; no new packages)

**Storage**: PostgreSQL 16, new table `app_settings` (see [data-model.md](data-model.md))

**Testing**: pytest in the backend container; SQLite in-memory for the router/model tests, as in `backend/tests/test_auth.py`

**Target Platform**: Docker Compose locally; Azure App Service + Static Web Apps in the demo deployment

**Project Type**: Web application (backend API + SPA)

**Performance Goals**: One small read per chat page load; no measurable impact on `/chat/ask`

**Constraints**: No rebuild after a change (read at runtime); plain-text rendering only; admin-only writes; chat must keep working when the read fails

**Scale/Scope**: One row, one screen, two endpoints, one dialog component

## Constitution Check

*GATE: checked before Phase 0 and re-checked after Phase 1.*

| Principle | Status | Note |
|---|---|---|
| I. Answers grounded in documents | Pass | Not affected. |
| II. Spec first | Pass | `spec.md` and checklist exist and pass; this plan follows them. |
| III. Tests before done | Pass | Test plan below; no real AI calls. |
| IV. Interchangeable providers | Pass | Not affected. |
| V. Secrets only in `.env` | Pass | No secrets involved. |
| VI. Embeddings fixed per installation | Pass | Not affected. |
| VII. Simplicity | Pass | Reuses `get_db`, `get_current_user`, `require_admin`, `init_db`, existing `api.js` helpers and `AuthContext`. No new route, no new package. |

Gate result: **pass**, no complexity to justify.

## Key Decisions

| Decision | Rationale |
|---|---|
| Single row keyed `chat_welcome` in `app_settings` (`key` PK, `value` JSON, `updated_at`) | Generic enough for future settings, simple enough for one row. Uses the `JSON` column type already used in `models.py`. |
| Database is the only text source; seed is an empty row | The admin owns all wording, so no default text lives in code or JSON. Chat shows only the parts that are non-empty. |
| Seed in `init_db()` after `create_all` | Runs at every start, inserts only when the row is missing. Never overwrites an admin's edit. |
| Stored value is read leniently; invalid -> empty text + log warning | Covers the "malformed configuration" edge case without a 500 on the chat page. Strict limits apply on save only. |
| Validation in Pydantic models (server) and mirrored in the dialog (client) | Server is the authority; client gives instant feedback. Limits are the same constants in both. |
| Admin editor as a dialog opened from the welcome screen, shown only if `user.role === "admin"` | No new route or nav entry (Simplicity). The only place the text is seen is the welcome screen. |
| Text rendered as React text nodes; no `dangerouslySetInnerHTML` | Meets FR-010 and SC-005 by construction. |
| Last write wins (single `UPDATE`/upsert) | Matches the spec's edge case; no optimistic locking needed for one row. |
| No Alembic | `init_db()` already uses `create_all`; a new table is created automatically. Existing tables are untouched. |

## Data Model Changes

- New table `app_settings` (see [data-model.md](data-model.md)).
- No changes to existing tables.

## API Changes

- `GET /settings/chat-welcome` - any authenticated user.
- `PUT /settings/chat-welcome` - admin only; 403 for members, 422 for invalid input.

Full contract in [contracts/chat-welcome-api.md](contracts/chat-welcome-api.md).

## Frontend Changes

- `frontend/src/api.js`: `getChatWelcome()`, `updateChatWelcome(body)`.
- `frontend/src/pages/ChatPage.jsx`: load config on mount into state, initialised from the bundled JSON so the screen
  never renders empty; render with text nodes; show "Edit welcome screen" button when `user.role === "admin"`.
- `frontend/src/components/ChatWelcomeEditor.jsx` (new): modal form, pre-filled, client-side checks, calls
  `updateChatWelcome`, reports server errors.
- `frontend/src/config/chatWelcome.json`: kept as the offline fallback (already exists).

## Backend Changes

- `backend/app/models.py`: `AppSetting` model.
- `backend/app/services/chat_welcome.py` (new): load/seed/validate helpers; returns the default when the stored value is missing or invalid.
- `backend/app/schemas.py`: `ChatWelcomeIn` (validated), `ChatWelcomeOut`.
- `backend/app/routers/settings.py` (new): the two endpoints, registered in `main.py`.
- `backend/app/db.py`: `init_db()` calls the seed helper after `create_all`.
- `backend/app/data/chat_welcome_default.json` (new): the default values.

## Project Structure

### Documentation (this feature)

```text
specs/002-chat-welcome-config/
├── spec.md
├── plan.md                  # this file
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── chat-welcome-api.md
├── checklists/
│   └── requirements.md
└── tasks.md                 # created by /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── data/chat_welcome_default.json   # new
│   ├── models.py                        # + AppSetting
│   ├── schemas.py                       # + ChatWelcomeIn/Out
│   ├── db.py                            # init_db seeds the default
│   ├── main.py                          # include settings router
│   ├── routers/settings.py              # new
│   └── services/chat_welcome.py         # new
└── tests/test_chat_welcome.py           # new

frontend/
└── src/
    ├── api.js                           # + getChatWelcome, updateChatWelcome
    ├── components/ChatWelcomeEditor.jsx # new
    ├── config/chatWelcome.json          # existing, offline fallback
    └── pages/ChatPage.jsx               # reads config, shows editor to admins
```

**Structure Decision**: Extend the existing web application layout. New files only where the pattern requires them
(router, service, model, one component). No new top-level folders.

## Testing Strategy

`backend/tests/test_chat_welcome.py`, SQLite in-memory like `test_auth.py`, no network:

- Seeding inserts the default when the row is missing and does not overwrite an existing row.
- Packaged default equals `frontend/src/config/chatWelcome.json` (keeps the two copies in step).
- GET returns the stored values for a member and for an admin.
- PUT as a member -> 403; PUT as admin -> 200 and the next GET returns the new values.
- Validation: empty title, empty description, 0 or 7 suggestions, blank suggestion, over-long badge/title/description/question -> 422 and nothing stored.
- Malformed stored value -> GET returns the default and logs a warning.
- HTML-like text is stored and returned as-is (rendering safety is enforced in the frontend, covered by a manual check in the quickstart).

Frontend is verified by build (`docker compose build frontend`) and the manual steps in [quickstart.md](quickstart.md).

## Complexity Tracking

No violations to justify.
