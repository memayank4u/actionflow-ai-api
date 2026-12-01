# API Specification — ActionFlow AI

**Document Version:** 1.0 (Phase 0)  
**Protocol:** REST over HTTP/HTTPS (JSON)  
**OpenAPI Docs:** `/docs` (Swagger UI), `/openapi.json` (Bruno/Postman importable)  
**Authentication:** `Authorization: Bearer <jwt_access_token>`

> **Path Convention:** FastAPI mounts all business routes at root paths matching the specification (`/auth/...`, `/agent/...`, `/tasks/...`, `/reminders/...`) and `/health` (optionally aliased under `/api/v1` via router prefix config if needed; default base URL `http://localhost:8000`).

---

## 1. Consistent Error Envelope & HTTP Status Codes

All error responses follow one canonical JSON structure:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable summary",
    "details": [
      { "field": "due_date", "issue": "Invalid ISO date format" }
    ],
    "request_id": "req_9f21a0..."
  }
}
```

Standard status codes:
- `200 OK` — Read/update/action succeeded
- `201 Created` — Resource created (`register`, `process`, `POST /tasks`, `POST /reminders`)
- `204 No Content` — Deletion succeeded (or `200 OK` with confirmation payload where noted)
- `400 Bad Request` — Business rule violation (e.g., approving an already-rejected suggestion)
- `401 Unauthorized` — Missing/expired/invalid JWT or bad credentials
- `404 Not Found` — Resource does not exist or belongs to another user
- `409 Conflict` — Duplicate email or idempotency state mismatch
- `422 Unprocessable Entity` — Pydantic schema validation failure / AI output invalid
- `429 Too Many Requests` — Rate limit exceeded on `/agent/process` or `/auth/login`
- `502 Bad Gateway` — External AI provider failure (never fakes success)

---

## 2. Health & User Endpoints

### `GET /health` (Public)
Returns database connectivity and active AI provider name (`mock` | `local` | `cloud`).
```json
{ "status": "ok", "database": "connected", "ai_provider": "mock", "version": "0.1.0" }
```

### `POST /auth/register` (Public)
- **Request:** `{ "name": "Alex", "email": "alex@example.com", "password": "StrongPassword123!", "timezone": "Asia/Kolkata" }`
- **Response (`201`):** `{ "access_token": "...", "token_type": "bearer", "user": { "id": "uuid", "name": "Alex", "email": "alex@example.com", "timezone": "Asia/Kolkata", "preferred_ai_provider": "mock" } }`

### `POST /auth/login` (Public)
- **Request:** `{ "email": "alex@example.com", "password": "StrongPassword123!" }`
- **Response (`200`):** Same token + user envelope.

### `GET /auth/me` (Authenticated)
- **Response (`200`):** Current user profile + `preferred_ai_provider`.

### `PATCH /auth/me` (Authenticated — Settings)
- **Request:** `{ "name": "Alex M", "timezone": "America/New_York" }`
- **Response (`200`):** Updated user profile.

---

## 3. Agent Endpoints

### `POST /agent/process` (Authenticated, Rate-Limited)
Processes raw user text through context enrichment, AI extraction, Pydantic validation, and action planning. Creates an `agent_sessions` record and 0..N `agent_suggestions` records in `awaiting_approval` state (or `completed` if 0 actionable tasks found).
- **Request:**
```json
{
  "input_text": "Please finish the homepage by Friday, send the updated quotation to the client and arrange a meeting for Monday.",
  "timezone": "Asia/Kolkata"
}
```
*(Validation: `input_text` trimmed, `1 <= len <= 10000` chars; `timezone` optional override validated against IANA DB, defaulting to `user.timezone`.)*
- **Response (`201`):**
```json
{
  "session_id": "7a8b...",
  "status": "awaiting_approval",
  "summary": "Three actions identified",
  "provider_used": "mock",
  "reference_date": "2026-12-01",
  "user_timezone": "Asia/Kolkata",
  "suggestions": [
    {
      "id": "1111...",
      "action_type": "create_task",
      "status": "pending",
      "confidence": 0.96,
      "due_date_confidence": 0.92,
      "source_text": "finish the homepage by Friday",
      "requires_clarification": false,
      "clarification_question": null,
      "payload": {
        "title": "Finish website homepage",
        "description": "Complete the homepage work",
        "priority": "high",
        "due_date": "2026-12-04"
      }
    }
  ]
}
```

### `GET /agent/sessions` (Authenticated, Paginated)
- **Query:** `?limit=20&offset=0&status=awaiting_approval`
- **Response (`200`):** `{ "items": [...], "total": 14, "limit": 20, "offset": 0 }`

### `GET /agent/sessions/{id}` (Authenticated)
Returns full session detail: input metadata, suggestions, approval decisions, and execution results.

### `POST /agent/suggestions/{id}/approve` (Authenticated, Idempotent)
Approves (with optional user edits) a pending suggestion and executes its mapped tool.
- **Headers:** Optional `Idempotency-Key: <client-uuid>` (defaults server-side to `approve:{suggestion_id}`).
- **Request (optional edits):**
```json
{
  "edited_payload": {
    "title": "Finish website homepage v2",
    "description": "Complete hero + pricing section",
    "priority": "high",
    "due_date": "2026-12-04"
  },
  "confirm_destructive": false
}
```
*(Note: If `action_type == "delete_task"`, `confirm_destructive: true` is mandatory or API returns `400 CONFIRMATION_REQUIRED`.)*
- **Response (`200`):**
```json
{
  "suggestion_id": "1111...",
  "decision": "edited_approved",
  "execution": {
    "id": "9999...",
    "tool_name": "create_task",
    "status": "succeeded",
    "result": { "task_id": "4444..." },
    "executed_at": "2026-12-01T12:20:00Z"
  }
}
```

### `POST /agent/suggestions/{id}/reject` (Authenticated)
- **Request:** `{ "reason": "Not needed right now" }` (optional)
- **Response (`200`):** `{ "suggestion_id": "1111...", "status": "rejected", "decision": "rejected" }`

---

## 4. Task Endpoints

### `GET /tasks` (Authenticated, Paginated & Filterable)
- **Query:** `?status=pending&priority=high&due_filter=today|upcoming|overdue&search=...&limit=20&offset=0`
- **Response (`200`):**
```json
{
  "items": [
    {
      "id": "4444...",
      "title": "Finish website homepage",
      "description": "Complete the homepage work",
      "priority": "high",
      "status": "pending",
      "due_date": "2026-12-04",
      "source_session_id": "7a8b...",
      "created_at": "2026-12-01T12:20:00Z",
      "updated_at": "2026-12-01T12:20:00Z"
    }
  ],
  "total": 1,
  "summary": {
    "total": 12,
    "due_today": 2,
    "upcoming": 6,
    "completed": 4
  }
}
```

### `POST /tasks` (Authenticated)
Direct manual task creation (`title`, optional `description`, `priority`, `due_date`). Returns `201`.

### `GET /tasks/{id}` (Authenticated)
Returns single task with associated reminders.

### `PATCH /tasks/{id}` (Authenticated)
Partial update (`title`, `description`, `priority`, `status`, `due_date`). Returns `200`.

### `DELETE /tasks/{id}` (Authenticated)
Deletes (or soft-deletes) user-owned task. Returns `204`.

### `POST /tasks/{id}/complete` (Authenticated)
Idempotently marks task `status = "completed"` and records `completed_at`. Cancels pending reminders if configured. Returns `200`.

---

## 5. Reminder Endpoints

### `GET /reminders` (Authenticated)
- **Query:** `?status=scheduled&task_id=...`
- **Response (`200`):** Paginated list of reminders with `scheduled_at` in ISO-8601 UTC.

### `POST /reminders` (Authenticated)
- **Request:** `{ "task_id": "4444...", "scheduled_at": "2026-12-04T09:00:00+05:30", "channel": "mobile_local" }`
- **Response (`201`):** Created reminder normalized to UTC.

### `DELETE /reminders/{id}` (Authenticated)
Cancels/deletes reminder owned by current user. Returns `204`.
