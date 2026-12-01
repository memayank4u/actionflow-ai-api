# Changelog — ActionFlow AI

## [0.1.0] - 2026-12-01
### Added
- **Phase 0:** Architecture, PRD, database schema, API spec, agent design, security, test plan, and roadmap documentation.
- **Phase 1–2:** FastAPI modular monolith, cross-dialect SQLAlchemy 2.0 models, Alembic migrations, JWT auth (`/auth/*`), user-isolated Task & Reminder CRUD APIs, rate limiting, and privacy-safe JSON logging.
- **Phase 3:** Pluggable `AIProvider` interface, deterministic `MockAIProvider`, Pydantic + date confidence validator, controlled `ToolRegistry` (6 tools), idempotent approval/execution pipeline, and 50-message synthetic test corpus.
- **Phase 4–5:** Clean Architecture + MVVM Flutter client (`Riverpod`, `GoRouter`, Material 3, centralized `AppStrings`/`AppColors`/`AppSpacing`/`ApiEndpoints`), responsive mobile/web shell, and platform reminder adapter.
- **Phase 7:** Cloudflare Workers Static Assets config (`wrangler.toml`), `Dockerfile`, `render.yaml`, synthetic demo seed script, and repository `AGENTS.md` standards.
