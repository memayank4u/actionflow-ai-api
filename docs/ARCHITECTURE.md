# System Architecture — ActionFlow AI

**Document Version:** 1.0 (Phase 0)  
**Architecture Style:** Modular Monolith (Clean Layered Backend + Feature-First Flutter Client)

---

## 1. Architectural Principles

1. **Modular Monolith First:** Single FastAPI deployable + single PostgreSQL database + single Flutter codebase targeting Android, iOS, and Web. No Redis, Kubernetes, microservices, or vector databases in v1.
2. **Strict Layer Separation:**
   - **Flutter:** `Presentation (Widgets)` -> `Application (Riverpod Notifiers)` -> `Domain (Models/Failures)` -> `Data (Repositories/Dio API Client)`. Zero business logic inside widgets.
   - **FastAPI:** `API Routers` -> `Services / Agent Orchestrator` -> `Tools` -> `Repositories` -> `SQLAlchemy Models (PostgreSQL)`.
3. **Controlled Agent Execution:** The AI model **never** touches SQLAlchemy, the database, or external systems directly. It returns untrusted JSON that passes through Pydantic validation, deterministic date/rule checks, user approval, and idempotent tool execution.
4. **Provider-Agnostic AI:** `AIProvider` interface decouples task management and agent orchestration from `MockAIProvider`, `OllamaAIProvider`, or future `CloudAIProvider`.

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Presentation Layer (Flutter 3.38.9 / Dart 3.10.8)"]
        M["Flutter Mobile (Android / iOS)"]
        W["Flutter Web Dashboard"]
        RP["Riverpod State + GoRouter + Shared Domain/Data"]
        LN["Local Reminder Adapter (Mobile Local / Web Browser)"]
        M --> RP
        W --> RP
        RP --> LN
    end

    subgraph Backend["Modular Monolith API (Python 3.14 / FastAPI)"]
        API["REST API Layer (/auth, /agent, /tasks, /reminders)"]
        AUTH["Auth & Rate Limit Middleware"]
        SVC["Task & Reminder Services"]
        ORCH["Agent Orchestrator (State Machine)"]
        VAL["Pydantic Schema & Date Validator"]
        TOOLS["Controlled Tool Registry"]
        AUDIT["Audit & Execution Logger"]

        API --> AUTH
        AUTH --> SVC
        AUTH --> ORCH
        ORCH --> VAL
        ORCH --> TOOLS
        TOOLS --> SVC
        ORCH --> AUDIT
        TOOLS --> AUDIT
    end

    subgraph AI["AI Provider Abstraction (Env-Configured)"]
        IFACE["AIProvider Interface"]
        MOCK["MockAIProvider (Default / Deterministic)"]
        LOCAL["LocalOllamaProvider (Optional)"]
        CLOUD["CloudAIProvider (Optional / Disabled by Default)"]
        IFACE --> MOCK
        IFACE --> LOCAL
        IFACE --> CLOUD
    end

    subgraph Data["Persistence Layer"]
        PG[("PostgreSQL (UUIDs, JSONB, Alembic Migrations)")]
    end

    RP -->|"HTTPS / JSON + JWT Bearer"| API
    ORCH -->|"Prompt + Context (TZ, Date)"| IFACE
    SVC --> PG
    AUDIT --> PG
    ORCH --> PG
```

---

## 3. Repository Structure (Monorepo)

```text
actionflow-ai/
├── apps/
│   └── flutter_app/
│       ├── lib/
│       │   ├── core/
│       │   │   ├── config/          # Env config, API base URL
│       │   │   ├── network/         # Dio client, JWT interceptor, error mapper
│       │   │   ├── router/          # GoRouter & auth redirect guards
│       │   │   ├── theme/           # Material 3 light/dark themes & spacing
│       │   │   └── widgets/         # Responsive shell, loading/empty/error states
│       │   ├── features/
│       │   │   ├── authentication/  # Login, register, auth state
│       │   │   ├── dashboard/       # Summary KPIs & upcoming tasks
│       │   │   ├── smart_inbox/     # Text input & agent trigger
│       │   │   ├── approval_center/ # Review, edit, approve/reject suggestions
│       │   │   ├── task_management/ # Task CRUD, filters, detail view
│       │   │   ├── agent_activity/  # Session timeline & tool executions
│       │   │   ├── notifications/   # Reminder scheduling & platform adapters
│       │   │   └── settings/        # Timezone, theme, provider status
│       │   └── main.dart
│       └── test/
├── backend/
│   ├── app/
│   │   ├── api/                     # FastAPI routers (v1) + dependencies
│   │   ├── core/                    # Config, security (JWT/hash), logging, rate limit
│   │   ├── models/                  # SQLAlchemy 2.0 ORM models
│   │   ├── schemas/                 # Pydantic v2 request/response & AI schemas
│   │   ├── repositories/            # User-scoped DB queries
│   │   ├── services/                # Auth, Task, Reminder, Approval, Audit services
│   │   ├── agents/                  # Orchestrator, ContextProcessor, Validator, Providers
│   │   ├── tools/                   # ToolRegistry + 6 controlled tools
│   │   └── main.py                  # FastAPI entrypoint & OpenAPI setup
│   ├── alembic/                     # Database migrations
│   └── tests/                       # pytest unit, AI edge-case, & API integration tests
├── docs/                            # Phase 0 architecture & planning specs
├── infrastructure/
│   └── docker-compose.yml           # PostgreSQL (+ optional backend service)
├── scripts/                         # Seed synthetic demo & test runner scripts
├── .env.example
├── .gitignore
└── README.md
```

---

## 4. Responsive Frontend Architecture (Flutter)

- **Navigation (`GoRouter`):** Declarative routes (`/login`, `/register`, `/dashboard`, `/inbox`, `/approvals`, `/tasks`, `/tasks/:id`, `/activity`, `/settings`) with auth state redirect guard.
- **Responsive Shell:**
  - **Mobile (`< 600px`):** `NavigationBar` bottom tabs (`Dashboard`, `Inbox`, `Approvals`, `Tasks`, `Activity`) + top app bar Settings icon.
  - **Tablet / Desktop Web (`>= 600px` / `>= 1024px`):** Persistent `NavigationRail` / extended sidebar + multi-column dashboard cards and split-pane detail views.
- **Reminder Strategy:** Abstract `ReminderPlatformService` with conditional/platform implementations:
  - *Android/iOS:* `flutter_local_notifications` + `timezone` package scheduled against the user's IANA timezone.
  - *Web:* In-app due-reminder polling banner + optional browser `Notification` API (only requested via explicit user action, with clear permission status messaging).

---

## 5. Backend & Data Flow Decisions

- **Async vs. Sync SQLAlchemy:** Use SQLAlchemy 2.0 with `psycopg` (v3) or `asyncpg`—pending Python 3.14 wheel verification in Phase 1 (see technical risks in `DEVELOPMENT_ROADMAP.md`).
- **Idempotency:** Approval requests carry or derive an `idempotency_key` (`approve:{suggestion_id}`) enforced by a unique constraint in `approvals` and `agent_executions`, preventing duplicate task creation on double-taps or network retries.
- **Timezone Handling:** All timestamps stored as `TIMESTAMP WITH TIME ZONE` (UTC) in PostgreSQL. Task `due_date` stored as `DATE` (or UTC-normalized timestamp where time is explicit; MVP v1 uses `DATE` + `reminders.scheduled_at` TIMESTAMPTZ) and rendered in the user's IANA `users.timezone`.
