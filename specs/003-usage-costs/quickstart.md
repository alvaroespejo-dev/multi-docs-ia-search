# Quickstart: Verify Usage and Cost Tracking

Prerequisites: the stack runs (`docker compose up -d --build`), an admin user exists, and at least one AI provider is configured.

## 1. Backend tests (no network)

```powershell
docker compose exec backend pytest -q tests/test_usage.py tests/test_usage_api.py
docker compose exec backend pytest -q
```

Expected: all tests pass; no AI calls.

## 2. Configure prices (optional)

In `.env`, set one line (JSON on a single line):

```text
MODEL_PRICES={"claude:claude-opus-5-5": {"input": 5, "output": 25}}
```

Then `docker compose up -d --force-recreate backend` (required after editing `.env`).

Expected: the backend starts; a malformed value logs a warning and does not stop startup.

## 3. Record usage

Ask two or three questions in the chat as an admin, with at least two models if configured.

## 4. Check the summary (API)

```powershell
curl.exe -s -H "Authorization: Bearer <admin-token>" "http://localhost:8001/usage/summary?group_by=model"
```

Expected: a `totals` object and one `groups` entry per model used; `calls` matches the questions asked (each question may create more than one call, for example a rewrite).

## 5. Check the Usage page

1. Sign in as admin, open **Usage** in the navigation bar.
2. Keep the default range (last 30 days) and group by **model**.
3. Expected: table with totals first; models without a price show "no price" and the incomplete-total note.
4. Change grouping to **day**: one row per day with activity.

## 6. Member is refused

Sign in as a member. The **Usage** link is not shown. Open `/usage` directly: you are redirected to `/chat`. A direct API call returns **403**.

## 7. Frontend build

```powershell
docker compose build frontend
```

Expected: build succeeds.
