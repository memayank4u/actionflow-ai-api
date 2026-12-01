# Project Agent Rules — ActionFlow AI (`actionflow-ai-api`)

These rules apply permanently to all code, refactors, and reviews in this repository.

## 1. Architecture: Modular Monolith (Clean Layered)
- `app/api/`: Thin FastAPI routers, dependency injection, HTTP status mapping only.
- `app/services/`: Business logic, orchestration, authorization checks, transaction boundaries.
- `app/repositories/`: User-scoped SQLAlchemy queries (`user_id` required on every user-owned lookup/mutation).
- `app/agents/` & `app/tools/`: Controlled agent state machine, `AIProvider` abstraction (`mock` default), Pydantic validation, deterministic date checks, and idempotent `ToolRegistry`.
- `app/models/` & `app/schemas/`: SQLAlchemy 2.0 cross-dialect models (`Uuid`, `JSON`) supporting both MariaDB/MySQL and PostgreSQL, plus strict Pydantic v2 contracts.

## 2. Security, Privacy & Reliability
- Never hardcode secrets or store API keys in the database; use `.env` via `Settings`.
- Never allow AI providers direct database access or autonomous external side effects.
- Every state-changing AI action requires explicit user approval and an `idempotency_key`.
- Never log passwords, JWTs, API keys, or raw `input_text`.
- Run `pytest` after meaningful changes; never claim tests pass without executing them.
