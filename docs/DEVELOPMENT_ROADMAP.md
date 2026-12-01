# Development Roadmap & Risk Register — ActionFlow AI

**Document Version:** 1.0 (Phase 0)  
**Target Timeline:** 4-Week Structured Execution Plan (Phases 0–7)

---

## 1. Environment Inspection Summary (Observed 2026-12-01)

| Tool / Runtime | Observed Status | Version / Details |
| :--- | :--- | :--- |
| **OS** | Windows (`windows_x64`) | Microsoft Windows [Version 10.0.19045.6466] |
| **Git** | Installed | `git version 2.45.1.windows.1` |
| **Flutter / Dart** | Installed (stable) | `Flutter 3.38.9` (`2026-01-28`), `Dart 3.10.8` |
| **Flutter Targets** | Detected | `Windows (desktop)`, `Chrome (158.0)`, `Edge (158.0)` *(Android emulator/device & iOS build host not yet connected)* |
| **Python / pip** | Installed | `Python 3.14.0` (`C:\Python314\python.exe`), `pip 25.2` (`uv` not installed) |
| **Docker** | **Not Installed** | `docker` and `docker compose` not found on PATH |
| **Local PostgreSQL** | **Not Installed** | `psql` and Postgres Windows services not found |
| **Local Ollama** | **Not Installed** | `ollama` not found (optional for Phase 3+) |

---

## 2. Phase Alignment & 4-Week Execution Schedule

| Timeline | Master Phases | Key Deliverables |
| :--- | :--- | :--- |
| **Day 1 (Done)** | **Phase 0 — Environment & Planning** | Environment inspection + `PRD.md`, `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `API_SPECIFICATION.md`, `AGENT_DESIGN.md`, `SECURITY.md`, `TEST_PLAN.md`, `DEVELOPMENT_ROADMAP.md`. |
| **Week 1** | **Phase 1 — Foundation & Phase 2 — Backend/DB** | Monorepo scaffold, FastAPI + SQLAlchemy + Alembic + Postgres running, `/health`, auth (`/register`, `/login`, `/me`), task & reminder CRUD APIs, initial `pytest` suite. |
| **Week 2** | **Phase 3 — AI Agent Engine** | `AIProvider` interface, deterministic `MockAIProvider`, Pydantic extraction + timezone date validator, `ActionPlanner`, `ToolRegistry` (6 tools), idempotent approval/execution, `audit_logs`, 50+ synthetic corpus tests. |
| **Week 3** | **Phase 4 — Flutter UI & Phase 5 — Integration** | Riverpod + GoRouter responsive shell (Mobile + Web), Auth, Dashboard, Smart Inbox, Approval Center, Task Management, Agent Activity, Settings, Mobile/Web reminders, real API wiring. |
| **Week 4** | **Phase 6 — QA/Security & Phase 7 — Demo/Launch** | Full `pytest` + `flutter test` + `flutter analyze`, cross-user isolation audit, synthetic demo seed script, Bruno/Postman docs, README, screenshots, and 60-second LinkedIn demo workflow. |

---

## 3. Technical Risks & Mitigations

1. **Docker & PostgreSQL Missing on Host Machine (HIGH — Blocks Phase 1 DB startup)**
   - *Finding:* Neither `docker` nor local `psql` is currently installed.
   - *Mitigation:* Install **Docker Desktop for Windows** (recommended so `infrastructure/docker-compose.yml` works identically everywhere) OR install **PostgreSQL 16/17 for Windows** locally before starting Phase 1.
2. **Python 3.14.0 Package Wheel Compatibility (MEDIUM-HIGH)**
   - *Finding:* Only `Python 3.14.0` is installed. Newer Python minor versions sometimes lack pre-built binary C-extension wheels (`cp314`) for packages like `asyncpg`, `psycopg2-binary`, or older `bcrypt`/`argon2-cffi` releases on Windows without Visual C++ Build Tools.
   - *Mitigation:* Verify pip wheel installation of `fastapi`, `pydantic`, `sqlalchemy`, `psycopg[binary]` (or `asyncpg`), `pwdlib[argon2]`, and `alembic` in a clean `.venv` at the start of Phase 1—or install Python 3.12/3.13 / run the backend inside Docker if any dependency lacks `cp314` wheels.
3. **iOS Testing Constraint on Windows (MEDIUM)**
   - *Finding:* Host OS is Windows; iOS builds/simulators require macOS + Xcode.
   - *Mitigation:* Keep Flutter code strictly cross-platform (no Windows/Android-only imports in shared code), test Android + Web + Windows locally, and build/test iOS on a Mac or macOS CI runner when ready.
4. **Web Browser Notification Permissions (LOW-MEDIUM)**
   - *Finding:* Browsers block automatic notification permission prompts without user gesture and do not support background mobile-style alarms when the tab is closed.
   - *Mitigation:* Implement in-app due-reminder banners in Flutter Web + an explicit "Enable Browser Notifications" toggle in Settings.
5. **Relative Date Edge Cases & Prompt Injection (MEDIUM)**
   - *Finding:* Ambiguous phrases ("next Friday" on a Friday, "soon") or adversarial text can cause wrong deadlines.
   - *Mitigation:* Enforce deterministic weekday math anchored to `reference_date` + `due_date_confidence < 0.70` -> `null` + `requires_clarification = true`; treat all input/AI output as untrusted data.

---

## 4. Open Decisions Needed Before Phase 1

1. **Local PostgreSQL Strategy:** Will you install **Docker Desktop** (so we run Postgres via `infrastructure/docker-compose.yml`) or **local PostgreSQL on Windows** before Phase 1?
2. **Workspace Root Folder:** Confirm whether you want the monorepo rooted at `d:\NewProduct\Interview Task\ai-problem-solver-lab\actionflow-ai\` (as created for Phase 0 docs) or moved directly to `d:\NewProduct\Interview Task\ai-problem-solver-lab\`.
3. **Android Emulator / Device Readiness:** Do you have an Android Studio emulator or physical Android device ready for Phase 4/5 testing, or should we verify `flutter doctor` in Phase 1?
4. **API Route Prefix:** Should endpoints be mounted directly at `/auth/...`, `/agent/...`, `/tasks/...`, `/reminders/...` (matching Section 11 verbatim) or under `/api/v1/...`? *(Currently specified at root `/auth/...`, `/agent/...`, `/tasks/...`, `/reminders/...` to match Section 11 verbatim.)*
