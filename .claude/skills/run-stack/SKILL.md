---
name: run-stack
description: Start, stop, rebuild and check the MultiDocsIASearch Docker stack (db, backend, frontend) and report the URLs. Use when asked to run the app, bring up services, or see why it is not responding.
user-invocable: true
---

# Run the MultiDocsIASearch stack

1. Make sure Docker Desktop is running (`docker info`). If not, start it and wait.
2. If `.env` is missing, create it from `.env.example` and set `JWT_SECRET` to a random value (`python -c "import secrets; print(secrets.token_hex(32))"`). Never print the secret or any API key.
3. Read `FRONTEND_PORT`, `BACKEND_PORT`, `DB_PORT` from `.env`. If a port is already taken (`docker ps`, `Get-NetTCPConnection -LocalPort <p>`), tell the user and suggest another value instead of stopping their other containers.
4. `docker compose up -d --build` (use `--force-recreate backend` after any `.env` change; `restart` does not reload it).
5. Check: `docker compose ps`; `curl http://localhost:<BACKEND_PORT>/health` returns `{"status":"ok",...,"pgvector":true}`; `curl -I http://localhost:<FRONTEND_PORT>` returns 200.
6. Report the URLs: web `http://localhost:<FRONTEND_PORT>`, API docs `http://localhost:<BACKEND_PORT>/docs`, database `localhost:<DB_PORT>` (`ragdb` / `raguser` / the password in `.env`).
7. On failure read `docker compose logs <service> --tail 50` and report the cause. A "key not set" message means the matching `*_API_KEY` in `.env` is empty.

Stopping: `docker compose down` (add `-v` only if the user wants the database and uploads deleted - confirm first).
