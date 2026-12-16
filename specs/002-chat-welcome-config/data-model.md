# Data Model: Chat Welcome Configuration

## Table `app_settings` (new)

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `key` | VARCHAR(100) | PRIMARY KEY | Fixed value `chat_welcome` for this feature. |
| `value` | JSON | NOT NULL | Object with the fields below. |
| `updated_at` | TIMESTAMPTZ | NOT NULL, default now(), updated on change | Last save time. |

### Value object (`value` for key `chat_welcome`)

| Field | Type | Required | Limits |
|---|---|---|---|
| `badge` | string | yes | 1-40 characters after trimming |
| `title` | string | yes | 1-120 characters after trimming |
| `description` | string | yes | 1-500 characters after trimming |
| `suggestions` | array of string | yes | 1-6 items; each 1-200 characters after trimming; no blank items |

## Validation rules (applied on save)
- All text is trimmed before length checks.
- Violations return 422 with the field name; nothing is written.

## Read rules
- If the row is missing: insert the default (seed), then return it.
- If the stored value fails the rules above: log a warning and return the default. The stored row is left unchanged until an admin saves.

## State
- Single row, no states. Each save replaces the whole value and sets `updated_at`.

## Relationships
- None. Not linked to users, sessions or documents. Who changed it is not recorded (out of scope per spec assumptions).
