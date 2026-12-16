# Research: Editable Chat Welcome Screen

No open `NEEDS CLARIFICATION` items remained after the spec step. The decisions below were made from the
existing code, not from external sources.

## Where the default text must live
- **Decision**: a copy in `backend/app/data/chat_welcome_default.json`, and the existing `frontend/src/config/chatWelcome.json` kept as the offline fallback. A backend test keeps them equal.
- **Rationale**: the backend Docker image only contains `backend/`, so it cannot read the frontend file at seed time.
- **Alternatives considered**: reading the frontend file via a shared folder or build step (adds build coupling); serving the frontend fallback from the API (defeats the fallback when the API is down).

## How to store configuration
- **Decision**: one `app_settings` row, JSON value, keyed `chat_welcome`.
- **Rationale**: one set of values; the JSON column type already exists in `models.py`.
- **Alternatives considered**: one table with four columns (more migration surface for no gain); one row per field (four writes per save, partial-save risk).

## Schema creation
- **Decision**: rely on `Base.metadata.create_all` in `init_db()`.
- **Rationale**: matches the current project; creates only the new table.
- **Alternatives considered**: Alembic (not used in this project; `db.py` says "swap for Alembic later").

## Admin editing location
- **Decision**: dialog opened from the welcome screen, visible to admins only.
- **Rationale**: keeps the change next to what it edits; avoids a new route and nav entry.
- **Alternatives considered**: a `/settings` page (new route, nav link, more code for one screen).

## Read failure behaviour
- **Decision**: the chat page starts with the bundled default, then replaces it with the stored value if the read succeeds.
- **Rationale**: the screen is never empty and the chat keeps working when the API is down (FR-006).
