# AGENTS.md

DocuMind is a minimal app for invoice extraction and chat.

## Project Structure

- `ai-service/` — FastAPI (invoice extraction & chat/RAG)
- `backend/` — Spring Boot (API & orchestration)
- `frontend/` — Angular (UI)
- `data/` — local data
- `docs/` — project documentation
- PostgreSQL + pgvector — database & vector storage
- Docker — containerization

## Rules

1. **Keep it minimal.** Implement only what the current task asks for. Do not refactor unrelated code or add abstractions early.
2. **No login.** Do not add authentication, user accounts, roles, or session management.
3. **No extra features.** Do not add unrequested endpoints, dashboards, settings, or tooling.
4. **Secrets in `.env`.** Read API keys, passwords, and other secrets from environment variables / `.env`. Never hardcode them or commit `.env`.
5. **Explain how to test, then stop.** After finishing each task, list the exact steps/commands to test your changes, then stop and wait for the next instruction.
