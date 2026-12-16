# Contract: Usage Summary API

Base path: `/usage`. Requires `Authorization: Bearer <token>` from an **admin** user.

## `GET /usage/summary`

Totals and grouped figures for a date range.

### Query parameters

| Name | Type | Required | Default | Rules |
|---|---|---|---|---|
| `from` | date (YYYY-MM-DD) | no | today minus 29 days (UTC) | Inclusive start. |
| `to` | date (YYYY-MM-DD) | no | today (UTC) | Inclusive end. |
| `group_by` | string | no | `model` | One of `user`, `model`, `day`. |

Rules:
- `from` must not be after `to`; otherwise **400** with `"'from' must be on or before 'to'"`.
- `to - from` must be at most 366 days; otherwise **400** with `"Range cannot exceed 366 days"`.
- An unknown `group_by` returns **422**.

### Response 200

```json
{
  "from": "2026-11-17",
  "to": "2026-12-16",
  "group_by": "model",
  "totals": {
    "calls": 42,
    "input_tokens": 120345,
    "output_tokens": 18230,
    "cost_usd": 0.512345,
    "unpriced_calls": 3
  },
  "groups": [
    {
      "key": "claude:claude-opus-5-5",
      "label": "claude / claude-opus-5-5",
      "calls": 30,
      "input_tokens": 100000,
      "output_tokens": 15000,
      "cost_usd": 0.5,
      "unpriced_calls": 0
    }
  ]
}
```

- `group_by=user`: `key` is the user id (or `null` for background work); `label` is the stored `user_email`, or `"(background)"` when no user.
- `group_by=day`: `key` and `label` are `YYYY-MM-DD` (UTC). Days without calls are omitted.
- `group_by=model`: `key` is `provider:model`.
- `cost_usd` is `null` in a group or totals when every row in it is unpriced.
- `totals.cost_usd` sums priced rows only; `totals.unpriced_calls` counts the rest.

### Errors

- **401**: missing or invalid token.
- **403**: user is not an admin (`"Admin access required"`).
- **400**: invalid range (see rules above).
- **422**: invalid parameter format.

## Frontend usage

- `getUsageSummary({ from, to, groupBy })` in `frontend/src/api.js` calls this endpoint.
- The Usage page shows the totals row first, then one row per group, and a note when `unpriced_calls > 0`: "Some calls have no price configured; cost totals are incomplete."
