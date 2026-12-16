# Research: Usage and Cost Tracking

## Token usage reported by each SDK

- **OpenAI chat**: `response.usage.prompt_tokens` and `response.usage.completion_tokens` (CompletionUsage; verified via Context7, `/openai/openai-python`).
- **Gemini**: `response.usage_metadata.prompt_token_count` and `response.usage_metadata.candidates_token_count` (verified via Context7, google-genai Python SDK).
- **Claude (anthropic SDK)**: `response.usage.input_tokens` and `response.usage.output_tokens`. Not yet verified through Context7 in this session; confirm during implementation (the adapter already reads `response.content` and `response.stop_reason`).
- **OpenAI embeddings**: `response.usage.prompt_tokens` (verify the exact field during implementation).
- **Voyage embeddings**: the result object exposes `total_tokens` (verify during implementation).
- **Gemini embeddings**: no reliable count in the response used by the adapter; treat as not reported and estimate.

**Decision**: use the reported counts when present; otherwise estimate with `ceil(len(text)/4)` and set `estimated=true`.
**Rationale**: matches FR-003 and avoids inventing numbers when the SDK is silent.
**Alternatives considered**: a tokenizer library per provider (new dependencies, not exact for Claude and Gemini); no estimate (violates FR-001).

## Where to record

- **Decision**: record in the two facades (`app/providers/llm/__init__.py:generate` and `app/services/embeddings.py`), after the provider returns, using a context scope for user, email, session and kind.
- **Rationale**: one place covers every call including retries and rewrites; failed calls never reach the record step.
- **Alternatives considered**: a LangGraph callback (ties recording to the graph, harder to test); recording in each adapter (duplicated code in six places).

## Price configuration

- **Decision**: `MODEL_PRICES` in `.env` as JSON keyed by `provider:model`, values `{input, output}` in USD per 1M tokens.
- **Rationale**: the spec requires `.env`; JSON keeps one variable for many models; parsed at startup.
- **Alternatives considered**: one variable per model (grows with every model); a table in the database (prices would then need an admin editor, which the spec excludes).

## Cost stability

- **Decision**: store `cost_usd` on each row at insert time.
- **Rationale**: FR-006 requires history to keep its cost when prices change.
- **Alternatives considered**: compute cost at query time (changes history).

## Day grouping

- **Decision**: `CAST(created_at AS DATE)` grouped in UTC.
- **Rationale**: works on PostgreSQL and SQLite; avoids time-zone logic in the API.
- **Alternatives considered**: `date_trunc` (PostgreSQL only, breaks SQLite tests).
