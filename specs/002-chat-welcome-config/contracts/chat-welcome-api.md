# Contract: Chat Welcome Settings API

Base path: `/settings`. All endpoints require `Authorization: Bearer <token>`.

## `GET /settings/chat-welcome`

Read the current welcome configuration.

- **Who**: any authenticated user (admin or member).
- **Response 200**:

```json
{
  "badge": "AI Knowledge Engine",
  "title": "How can I assist you today?",
  "description": "Ask questions regarding your institution’s policies, handbooks, regulations, or documentation. Every response is synthesized with exact document and page citations.",
  "suggestions": [
    "What are the main points of these documents?",
    "Summarize the key compliance requirements and rules.",
    "What is the standard procedure outlined in the documents?"
  ],
  "updated_at": "2026-12-16T10:00:00Z"
}
```

- `updated_at` is `null` when the value is the default that was never saved.
- **Response 401**: missing or invalid token.
- **Response 500**: database unreachable. The frontend then uses its bundled default.

## `PUT /settings/chat-welcome`

Replace the welcome configuration.

- **Who**: admin only. Members receive **403** (`"Admin access required"`).
- **Request body**: same fields as the GET response, without `updated_at`.

```json
{
  "badge": "AI Knowledge Engine",
  "title": "How can I assist you today?",
  "description": "…",
  "suggestions": ["…", "…"]
}
```

- **Response 200**: the saved configuration, same shape as GET.
- **Response 422**: any field missing, blank, or over its limit (see [data-model.md](../data-model.md)). Nothing is stored.
- **Response 401 / 403**: as above.

## Frontend usage

- `getChatWelcome()` -> `GET`; on error, the chat page keeps its bundled default.
- `updateChatWelcome(body)` -> `PUT`; the dialog shows the `detail` text from a 422 or 403 response.
- The chat page calls `getChatWelcome()` once on mount. A saved change is visible on the next page load (FR-011).

## Safety

- Values are plain text. The API stores them unchanged; the frontend renders them as text nodes, so markup is never interpreted.
