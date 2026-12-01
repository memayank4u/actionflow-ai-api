# Database Schema — ActionFlow AI

**Document Version:** 1.0 (Phase 0)  
**Database Engine:** PostgreSQL 16+  
**ORM / Migrations:** SQLAlchemy 2.0 + Alembic  
**Primary Key Strategy:** `UUID` (v4 generated in application/DB via `gen_random_uuid()`)

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ tasks : "owns"
    users ||--o{ agent_sessions : "initiates"
    users ||--o{ reminders : "receives"
    users ||--o{ audit_logs : "generates"

    agent_sessions ||--o{ agent_suggestions : "produces"
    agent_suggestions ||--o| approvals : "receives"
    agent_suggestions ||--o{ agent_executions : "triggers"

    tasks ||--o{ reminders : "has"
    agent_sessions ||--o{ tasks : "sources (nullable)"

    users {
        uuid id PK
        varchar name
        varchar email UK
        varchar password_hash
        varchar timezone
        varchar preferred_ai_provider
        timestamptz created_at
        timestamptz updated_at
    }

    tasks {
        uuid id PK
        uuid user_id FK
        uuid source_session_id FK
        varchar title
        text description
        varchar priority
        varchar status
        date due_date
        timestamptz completed_at
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    agent_sessions {
        uuid id PK
        uuid user_id FK
        text input_text
        varchar input_hash
        varchar user_timezone
        date reference_date
        varchar provider_used
        text summary
        varchar status
        text error_message
        timestamptz created_at
        timestamptz updated_at
    }

    agent_suggestions {
        uuid id PK
        uuid session_id FK
        uuid user_id FK
        varchar action_type
        jsonb payload
        jsonb edited_payload
        float confidence
        float due_date_confidence
        text source_text
        boolean requires_clarification
        text clarification_question
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }

    approvals {
        uuid id PK
        uuid suggestion_id FK
        uuid user_id FK
        varchar decision
        text reason
        varchar idempotency_key UK
        timestamptz approved_at
    }

    agent_executions {
        uuid id PK
        uuid suggestion_id FK
        uuid user_id FK
        varchar tool_name
        varchar idempotency_key UK
        varchar status
        jsonb result
        text error_message
        timestamptz executed_at
    }

    reminders {
        uuid id PK
        uuid task_id FK
        uuid user_id FK
        timestamptz scheduled_at
        varchar channel
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }

    audit_logs {
        uuid id PK
        uuid user_id FK
        varchar event_type
        varchar entity_type
        uuid entity_id
        jsonb metadata
        timestamptz created_at
    }
```

---

## 2. Table Specifications & Constraints

### 2.1 `users`
- `id`: `UUID PRIMARY KEY`
- `name`: `VARCHAR(120) NOT NULL`
- `email`: `VARCHAR(255) NOT NULL UNIQUE` (stored lowercase, trimmed)
- `password_hash`: `VARCHAR(255) NOT NULL` (Argon2id/bcrypt; never plain text)
- `timezone`: `VARCHAR(64) NOT NULL DEFAULT 'UTC'` (validated IANA zone, e.g., `Asia/Kolkata`, `America/New_York`)
- `preferred_ai_provider`: `VARCHAR(32) NOT NULL DEFAULT 'mock'` (`mock` | `local` | `cloud` — preference only; **never store API keys in DB**)
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`

### 2.2 `tasks`
- `id`: `UUID PRIMARY KEY`
- `user_id`: `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `source_session_id`: `UUID NULL REFERENCES agent_sessions(id) ON DELETE SET NULL`
- `title`: `VARCHAR(200) NOT NULL`
- `description`: `TEXT NULL`
- `priority`: `VARCHAR(16) NOT NULL DEFAULT 'medium'` (`low` | `medium` | `high`)
- `status`: `VARCHAR(20) NOT NULL DEFAULT 'pending'` (`pending` | `in_progress` | `completed` | `cancelled`)
- `due_date`: `DATE NULL` (interpreted in user's timezone; `NULL` when omitted or unresolved)
- `completed_at`: `TIMESTAMPTZ NULL`
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- `deleted_at`: `TIMESTAMPTZ NULL` (supports safe soft-delete or hard-delete via confirmed `delete_task` tool)
- **Indexes:**
  - `idx_tasks_user_status_due` on `(user_id, status, due_date)` WHERE `deleted_at IS NULL`
  - `idx_tasks_user_created` on `(user_id, created_at DESC)`

### 2.3 `agent_sessions`
- `id`: `UUID PRIMARY KEY`
- `user_id`: `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `input_text`: `TEXT NOT NULL` (length bounded to 10,000 chars in API validation)
- `input_hash`: `VARCHAR(64) NOT NULL` (SHA-256 of normalized text + date for duplicate inspection)
- `user_timezone`: `VARCHAR(64) NOT NULL`
- `reference_date`: `DATE NOT NULL` (user's local date at submission time)
- `provider_used`: `VARCHAR(32) NOT NULL` (`mock` | `local` | `cloud`)
- `summary`: `TEXT NULL`
- `status`: `VARCHAR(32) NOT NULL` (`received` | `processing` | `suggestions_ready` | `awaiting_approval` | `approved` | `rejected` | `executing` | `completed` | `failed`)
- `error_message`: `TEXT NULL`
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indexes:**
  - `idx_sessions_user_created` on `(user_id, created_at DESC)`
  - `idx_sessions_user_status` on `(user_id, status)`

### 2.4 `agent_suggestions`
- `id`: `UUID PRIMARY KEY`
- `session_id`: `UUID NOT NULL REFERENCES agent_sessions(id) ON DELETE CASCADE`
- `user_id`: `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE` (denormalized for direct O(1) user isolation check)
- `action_type`: `VARCHAR(32) NOT NULL` (`create_task` | `update_task` | `complete_task` | `delete_task` | `schedule_reminder` | `list_tasks`)
- `payload`: `JSONB NOT NULL` (original AI-extracted structured object)
- `edited_payload`: `JSONB NULL` (user-modified fields prior to approval)
- `confidence`: `DOUBLE PRECISION NOT NULL` (`0.0` to `1.0`)
- `due_date_confidence`: `DOUBLE PRECISION NOT NULL DEFAULT 0.0` (`0.0` to `1.0`)
- `source_text`: `TEXT NOT NULL`
- `requires_clarification`: `BOOLEAN NOT NULL DEFAULT FALSE`
- `clarification_question`: `TEXT NULL`
- `status`: `VARCHAR(24) NOT NULL DEFAULT 'pending'` (`pending` | `edited` | `approved` | `rejected` | `executed` | `failed`)
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indexes:**
  - `idx_suggestions_session` on `(session_id)`
  - `idx_suggestions_user_status` on `(user_id, status)`

### 2.5 `approvals`
- `id`: `UUID PRIMARY KEY`
- `suggestion_id`: `UUID NOT NULL UNIQUE REFERENCES agent_suggestions(id) ON DELETE CASCADE` (1 final decision per suggestion)
- `user_id`: `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `decision`: `VARCHAR(24) NOT NULL` (`approved` | `edited_approved` | `rejected`)
- `reason`: `TEXT NULL`
- `idempotency_key`: `VARCHAR(128) NOT NULL UNIQUE`
- `approved_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`

### 2.6 `agent_executions`
- `id`: `UUID PRIMARY KEY`
- `suggestion_id`: `UUID NOT NULL REFERENCES agent_suggestions(id) ON DELETE CASCADE`
- `user_id`: `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `tool_name`: `VARCHAR(32) NOT NULL`
- `idempotency_key`: `VARCHAR(128) NOT NULL UNIQUE` (prevents duplicate tool writes)
- `status`: `VARCHAR(20) NOT NULL` (`pending` | `succeeded` | `failed`)
- `result`: `JSONB NULL` (e.g., `{"task_id": "..."}`)
- `error_message`: `TEXT NULL`
- `executed_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indexes:**
  - `idx_executions_user_time` on `(user_id, executed_at DESC)`
  - `idx_executions_suggestion` on `(suggestion_id)`

### 2.7 `reminders`
- `id`: `UUID PRIMARY KEY`
- `task_id`: `UUID NOT NULL REFERENCES tasks(id) ON DELETE CASCADE`
- `user_id`: `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `scheduled_at`: `TIMESTAMPTZ NOT NULL` (UTC; converted from user's timezone)
- `channel`: `VARCHAR(24) NOT NULL DEFAULT 'in_app'` (`mobile_local` | `web_notification` | `in_app`)
- `status`: `VARCHAR(20) NOT NULL DEFAULT 'scheduled'` (`scheduled` | `triggered` | `dismissed` | `cancelled`)
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indexes:**
  - `idx_reminders_user_due` on `(user_id, status, scheduled_at)`

### 2.8 `audit_logs`
- `id`: `UUID PRIMARY KEY`
- `user_id`: `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `event_type`: `VARCHAR(64) NOT NULL` (e.g., `auth.login`, `agent.session_created`, `agent.suggestion_approved`, `tool.execution_failed`)
- `entity_type`: `VARCHAR(32) NOT NULL`
- `entity_id`: `UUID NULL`
- `metadata`: `JSONB NOT NULL DEFAULT '{}'` (sanitized—never stores raw passwords, JWTs, API keys, or sensitive user prose)
- `created_at`: `TIMESTAMPTZ NOT NULL DEFAULT NOW()`
- **Indexes:**
  - `idx_audit_user_created` on `(user_id, created_at DESC)`

---

## 3. Data Integrity & Deletion Rules

1. **Strict Tenant/User Isolation:** Every repository method requires `user_id: UUID` and filters `WHERE user_id = :user_id`. Accessing another user's UUID returns `404 Not Found` (preventing ID enumeration) or `403 Forbidden` consistently per policy in `SECURITY.md`.
2. **No Secret Storage:** AI API keys live exclusively in environment variables on the server; `users.preferred_ai_provider` only stores an enum string.
3. **Idempotent Execution:** `approvals.suggestion_id` (`UNIQUE`) + `agent_executions.idempotency_key` (`UNIQUE`) guarantee that retrying `POST /agent/suggestions/{id}/approve` returns the existing execution result instead of duplicating a task.
