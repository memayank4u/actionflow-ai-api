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
5. (Optional) Seed or reset synthetic demo data (set a private password via `DEMO_USER_PASSWORD`):
   ```bash
   set DEMO_USER_PASSWORD=YourLocalDemoPassword!
   .venv\Scripts\python.exe scripts/seed_demo.py --reset
   ```
6. Run server:
   ```bash
   .venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   Sign in using the `DEMO_USER_EMAIL` / `DEMO_USER_PASSWORD` configured for `scripts/seed_demo.py`.

## Testing
```bash
.venv\Scripts\pytest.exe -v
```
Runs **65 pytest test cases** covering auth, cross-user isolation, task/reminder CRUD, approval idempotency, destructive confirmation gate, and a 50-message synthetic AI extraction suite (verified in CI on MariaDB 10.4 and PostgreSQL 16).

## 60-Second Demo Workflow
1. **0–10s:** Open ActionFlow AI and copy a real-world note (*"Please finish the homepage by Friday, send the updated quotation to the client and arrange a meeting for Monday."*).
2. **10–20s:** Paste content from emails, WhatsApp messages, or meeting notes into **Smart Inbox** and click **Process with ActionFlow**.
3. **20–35s:** Review the 3 extracted suggestions, priorities, and timezone-resolved deadlines.
4. **35–45s:** Edit one suggestion inline and click **Approve & Execute** in **Approval Center**.
5. **45–55s:** Show the approved tasks synced in **Dashboard** & **Tasks**.
6. **55–60s:** Verify the same 3 tasks across **Android Mobile** and **Flutter Web**.
