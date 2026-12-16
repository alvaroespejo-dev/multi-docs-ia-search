# Data Model: Usage and Cost Tracking

## Table `usage_events` (new)

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | BIGINT | PRIMARY KEY | Auto-increment. |
| `created_at` | TIMESTAMPTZ | NOT NULL, default now(), indexed | UTC time of the call. |
| `user_id` | INTEGER | NULL, FK `users.id` ON DELETE SET NULL, indexed | Empty for background work (indexing). |
| `user_email` | VARCHAR(255) | NULL | Snapshot of the user's email when recorded; survives user deletion. |
| `session_id` | INTEGER | NULL, FK `chat_sessions.id` ON DELETE SET NULL | Empty for indexing. |
| `kind` | VARCHAR(40) | NOT NULL | One of: `chat`, `rewrite`, `small_talk`, `reformulate`, `query_embedding`, `document_embedding`. New kinds need no migration. |
| `provider` | VARCHAR(20) | NOT NULL | `gemini`, `claude`, `openai`, `voyage`. |
| `model` | VARCHAR(100) | NOT NULL | Model id as sent to the provider. |
| `input_tokens` | INTEGER | NOT NULL, default 0, >= 0 | Reported or estimated. |
| `output_tokens` | INTEGER | NOT NULL, default 0, >= 0 | Reported or estimated; 0 for embeddings. |
| `estimated` | BOOLEAN | NOT NULL, default false | True when tokens were estimated. |
| `cost_usd` | NUMERIC(12,6) | NULL | Empty when no price is configured for `provider:model`. |

**Indexes**: `(created_at)`, `(user_id)`.

## Price entry (configuration, not stored)

Read from `MODEL_PRICES` (JSON object):

| Key | Value | Unit |
|---|---|---|
| `"<provider>:<model>"` | `{"input": number, "output": number}` | USD per 1,000,000 tokens |

Example: `{"claude:claude-opus-5-5": {"input": 5, "output": 25}}`.

## Validation rules

- `input_tokens`, `output_tokens` must be zero or positive.
- `cost_usd` = `round((input_tokens * input_price + output_tokens * output_price) / 1000000, 6)` when a price exists; otherwise `NULL`.
- A malformed `MODEL_PRICES` (not JSON, or an entry without numeric `input` and `output`) is ignored entry-by-entry with a warning; affected models have `cost_usd = NULL`.

## Aggregates (computed, not stored)

| Field | Meaning |
|---|---|
| `calls` | Number of rows in the group. |
| `input_tokens`, `output_tokens` | Sums. |
| `cost_usd` | Sum of non-null costs. |
| `unpriced_calls` | Rows with `cost_usd` NULL. |

## Relationships

- `user_id` -> `users.id` (optional).
- `session_id` -> `chat_sessions.id` (optional).
