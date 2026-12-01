# ActionFlow AI — Backend API & Controlled AI Agent

Python FastAPI backend and controlled AI agent orchestration engine for **ActionFlow AI**.

## Stack
- **Framework:** FastAPI + Pydantic v2
- **Database & Migrations:** SQLAlchemy 2.0 + Alembic (cross-dialect: local XAMPP MariaDB/MySQL or Neon PostgreSQL)
- **Auth & Security:** Argon2id (`pwdlib`), JWT (`pyjwt`), strict `user_id` isolation, sliding-window rate limiting
- **AI Abstraction:** `AIProvider` (`MockAIProvider` default, optional `LocalOllamaProvider`, config-gated `CloudAIProvider`)

## Local Setup (XAMPP MySQL / MariaDB)
1. Start **MySQL** in XAMPP Control Panel (`127.0.0.1:3306`).
2. Copy `.env.example` to `.env` (configured for `mysql+pymysql://root:@127.0.0.1:3306/actionflow_ai`).
3. Create virtualenv & install dependencies:
   ```bash
   python -m venv .venv
   .venv\Scripts\pip.exe install -r requirements.txt
   ```
4. Apply migrations:
   ```bash
   .venv\Scripts\alembic.exe upgrade head
   ```
5. (Optional) Seed synthetic demo data:
   ```bash
   .venv\Scripts\python.exe scripts/seed_demo.py
   ```
6. Run server:
   ```bash
   .venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   Sign in with `demo@example.com` / `DemoPass123!` (seeded by `scripts/seed_demo.py`).

## Testing
```bash
.venv\Scripts\pytest.exe -v
```
Includes auth, cross-user isolation, task/reminder CRUD, approval idempotency, destructive confirmation gate, and a 50-message synthetic AI extraction test suite.

## 60-Second Demo Workflow
1. **0–10s:** Open ActionFlow AI and show a normal everyday message (*"Please finish the homepage by Friday, send the updated quotation to the client and arrange a meeting for Monday."*).
2. **10–20s:** Paste into **Smart Inbox** and click **Process with ActionFlow**.
3. **20–35s:** Review the 3 extracted tasks, priorities, and timezone-resolved deadlines.
4. **35–45s:** Edit one task and click **Approve & Execute** in **Approval Center**.
5. **45–55s:** Show the approved tasks live in **Dashboard** & **Tasks**.
6. **55–60s:** Show the same synced tasks on **Android Mobile (Vivo)** and **Flutter Web**.
