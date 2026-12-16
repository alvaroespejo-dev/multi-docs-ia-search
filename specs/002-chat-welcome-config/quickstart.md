# Quickstart: Verify the Editable Welcome Screen

Prerequisites: the stack runs (`docker compose up -d --build`), at least one user is registered, and the first
registered user is an admin.

## 1. Backend tests

```powershell
docker compose exec backend pytest -q tests/test_chat_welcome.py
docker compose exec backend pytest -q
```

Expected: all tests pass; no network calls.

## 2. Defaults are seeded

```powershell
curl.exe -s http://localhost:8000/health
```

Then log in as any user and call `GET /settings/chat-welcome` (see [contract](contracts/chat-welcome-api.md)).
Expected: the default values, `updated_at` null.

## 3. Member cannot edit

Log in as a member and call `PUT /settings/chat-welcome` with any body.
Expected: **403**. The welcome screen shows no "Edit welcome screen" button.

## 4. Admin edits and the change appears

1. Log in as admin and open the chat with no messages.
2. Click **Edit welcome screen**, change the title, save.
3. Reload the chat page.

Expected: the new title is shown; no rebuild was needed.

## 5. Validation

In the dialog, clear the title and save; then add a seventh suggested question and save.
Expected: the dialog blocks or reports the error; the stored values are unchanged.

## 6. Plain-text safety

Set the description to `<b>bold</b> <img src=x onerror=alert(1)>` and save. Reload.
Expected: the text is shown literally; no bold text, no alert.

## 7. Fallback

Stop the database (`docker compose stop db`) and reload the chat page.
Expected: the bundled default welcome text is shown; the page does not crash. Restart with `docker compose start db`.

## 8. Frontend build

```powershell
docker compose build frontend
```

Expected: build succeeds.
