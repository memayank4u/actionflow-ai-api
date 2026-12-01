# Security & Privacy Specification — ActionFlow AI

**Document Version:** 1.0 (Phase 0)

---

## 1. Threat Model & Core Security Controls

| Area | Control | Implementation Rule |
| :--- | :--- | :--- |
| **Password Security** | Strong hashing | Hash passwords with Argon2id (or bcrypt via `pwdlib`/`bcrypt` verified on Python 3.14). Never store or log plain-text passwords. Minimum password length: 8 chars (max 128). |
| **Authentication** | Signed JWT Bearer | Short-lived access tokens (e.g., 60 min) signed with HS256 using `JWT_SECRET_KEY` from `.env`. Reject missing, expired, or tampered tokens with `401 Unauthorized`. |
| **User Data Isolation** | Mandatory `user_id` scoping | Every repository query (`tasks`, `agent_sessions`, `agent_suggestions`, `approvals`, `agent_executions`, `reminders`, `audit_logs`) filters by `current_user.id`. Cross-user access returns `404 Not Found` to prevent UUID enumeration. |
| **AI Secret Isolation** | Server-only `.env` | API keys (`AI_API_KEY`, `JWT_SECRET_KEY`, `DATABASE_URL`) reside strictly in `.env` on the backend. Never stored in PostgreSQL, never embedded in Flutter source/builds, and never committed to Git. |
| **Untrusted AI Output** | Schema + Tool Whitelist | AI responses are untrusted data. Only `ToolRegistry` whitelisted tools execute; Pydantic validates all fields; `AIProvider` has zero DB credentials or SQL access. |
| **Human Approval Gate** | Zero silent actions | External messaging (email, WhatsApp, calendar) is disabled in v1. State mutations only occur via `POST /agent/suggestions/{id}/approve` or explicit user REST calls. `delete_task` requires `confirm_destructive: true`. |
| **Idempotency** | Replay & duplicate guard | Unique `idempotency_key` on `approvals` and `agent_executions` prevents duplicate tasks on double-clicks or retries. |
| **Input & Size Limits** | Abuse prevention | Enforce `input_text` <= `10,000` characters, `title` <= `200`, `description` <= `5,000`, request body limit on FastAPI middleware. |
| **Rate Limiting** | Endpoint throttling | Apply sliding-window/token-bucket rate limits on `POST /agent/process` (e.g., 20 req/min/user) and `POST /auth/login` (e.g., 10 req/min/IP) returning `429 Too Many Requests`. |
| **Privacy-Safe Logging** | Structured & redacted | Emit JSON logs with `request_id`, `user_id`, `session_id`, HTTP status, and latency. **Never log** `input_text`, `password`, `Authorization` headers, or full task descriptions in application logs or `audit_logs.metadata`. |
| **Safe Error Handling** | No stack trace leaks | Global FastAPI exception handler returns canonical error JSON (`code`, `message`, `request_id`) and hides internal SQL/stack details in production mode. |
| **CORS & Transport** | Explicit origins | Restrict `CORS_ORIGINS` via `.env` (no wildcard `*` with credentials in production). Enforce HTTPS in deployment (`PHASE 7`). |

---

## 2. Synthetic Data & Privacy Hygiene

- All development, demo accounts, screenshots, and automated test suites use **100% synthetic test data** (no real customer emails, phone numbers, or private messages).
- `.gitignore` excludes `.env`, `*.pem`, `*.key`, local SQLite/DB dumps, and build artifacts. `.env.example` provides non-secret placeholders only.
