# Product Requirements Document (PRD) — ActionFlow AI

**Document Version:** 1.0 (Phase 0)  
**Date:** 2026-12-01  
**Product Tagline:** *From everyday information to completed actions.*

---

## 1. Executive Summary & Vision

ActionFlow AI is a cross-platform personal productivity application powered by a **controlled AI agent workflow**. Users paste everyday unstructured text—chat messages, emails, meeting notes, instructions, or personal reminders—and ActionFlow AI extracts structured tasks, infers priorities and timezone-aware deadlines, identifies ambiguities, and presents suggested actions for **explicit human approval** before executing any state-changing tool.

**Core Principle:** *AI suggests what to do; deterministic application services control what actually happens.* No task mutation, deletion, or future external action occurs without explicit user approval.

---

## 2. Target Scope (MVP v1)

### In-Scope (Personal Productivity MVP)
- **Single-user isolated workspaces:** Personal registration, login, timezone preferences, and user-isolated data.
- **Cross-platform Flutter client:** Android, iOS, and responsive Web dashboard sharing domain logic and Riverpod state management.
- **Smart Inbox:** Paste/submit everyday text and submit to the agent pipeline.
- **Controlled AI Agent Workflow:** Pluggable AI provider abstraction (`mock`, optional `local` via Ollama, optional `cloud`), starting with a deterministic `MockAIProvider` for zero-cost local development and testing.
- **Approval Center:** Edit, approve, or reject individual extracted suggestions; idempotent execution via registered tools.
- **Task Management:** View, filter, create, update, complete, and delete tasks (with explicit confirmation).
- **Agent Activity & Audit History:** Inspect what the agent received, extracted, flagged, and executed.
- **Reminders & Notifications:** Timezone-aware local notifications on mobile and permission-aware reminder experience on web.

### Out-of-Scope (Deferred Beyond v1)
- Multi-company/multi-tenant organizations, team permissions, and SaaS billing.
- Autonomous outbound sending (emails, WhatsApp messages, calendar invites).
- Voice/audio transcription, OCR image scanning, Redis/Kubernetes/microservices, or vector databases.

---

## 3. User Personas

1. **Busy Individual / Professional (Primary):** Receives scattered instructions across Slack, WhatsApp, email, and meetings; wants to convert messy text into an organized, deadline-accurate task list in seconds without manual retyping.
2. **Technical Hiring Manager / LinkedIn Reviewer (Demo Audience):** Evaluates practical AI engineering rigor—structured Pydantic outputs, human-in-the-loop approvals, idempotency, security isolation, and automated test coverage rather than a generic LLM chat wrapper.

---

## 4. Functional Requirements

| ID | Module | Requirement | Priority |
| :--- | :--- | :--- | :---: |
| FR-01 | Authentication | Users can register (`name`, `email`, `password`, `timezone`), log in, and fetch their profile (`/auth/me`). | Must |
| FR-02 | Dashboard | Displays total tasks, due today, upcoming, completed, pending approvals count, and recent agent activity. | Must |
| FR-03 | Smart Inbox | Large text input area + prominent "Process with ActionFlow" button; enforces size limits and shows real loading/error states. | Must |
| FR-04 | AI Extraction | Extracts multiple tasks per input with `title`, `description`, `priority` (`low`/`medium`/`high`), `due_date` (`null` if missing), `due_date_confidence`, `source_text`, `requires_clarification`, `clarification_question`. | Must |
| FR-05 | Date & Timezone | Relative dates (e.g., "Friday", "tomorrow", "Monday") resolve deterministically using the user's stored IANA timezone and current reference date; ambiguous dates trigger `requires_clarification = true` instead of guessing. | Must |
| FR-06 | Approval Center | Users can edit fields (`title`, `priority`, `due_date`, `description`), approve individually, or reject individual suggestions. | Must |
| FR-07 | Tool Execution | Approved suggestions execute strictly through registered tools (`create_task`, `update_task`, `complete_task`, `delete_task`, `schedule_reminder`, `list_tasks`) with idempotency keys preventing duplicate writes. | Must |
| FR-08 | Task Management | Full CRUD + `complete` endpoint, search/filter by status/priority/due date, and explicit confirmation on delete. | Must |
| FR-09 | Agent Activity | Chronological session list and detail view showing session state, suggestions, approval decisions, and execution results/errors. | Must |
| FR-10 | Reminders | Create/list/cancel reminders tied to tasks; surface due reminders via mobile local notifications and web reminder banners/browser notifications (with explicit permission prompt). | Must |
| FR-11 | Settings | Update user timezone, light/dark theme preference, and inspect active AI provider mode (no API keys stored or exposed to client). | Should |

---

## 5. Non-Functional Requirements

- **Security & Isolation:** Argon2/bcrypt password hashing, JWT bearer auth, strict `user_id` ownership checks on every query, Pydantic input/output validation, rate-limited `/agent/process`, and zero sensitive user text or secrets in logs.
- **Reliability:** Idempotent approval/execution endpoints (`idempotency_key`), explicit agent state machine, and graceful fallback errors when an AI provider fails or returns invalid JSON.
- **Performance:** Mock extraction completes in `<300ms`; task CRUD endpoints respond in `<200ms` locally; responsive Flutter layouts from `360px` mobile to `1440px+` desktop web.
- **Testability:** 100% testable end-to-end without paid AI APIs, backed by a 50+ synthetic message test suite.

---

## 6. Definition of Success (MVP v1)

1. User registers, logs in, and sets timezone.
2. User pastes an everyday message containing 2+ tasks with mixed priorities and relative/missing dates.
3. Agent extracts structured tasks accurately, flags missing/ambiguous dates without inventing them, and awaits approval.
4. User edits, rejects, or approves suggestions; approved tasks persist in PostgreSQL with zero duplicates on retry.
5. Tasks and reminders work on both Flutter Web and Flutter mobile, and full `pytest` + `flutter test` suites pass.
