# AI Agent Design — ActionFlow AI

**Document Version:** 1.0 (Phase 0)  
**Design Paradigm:** Controlled, Human-in-the-Loop, Deterministic-Validated Agent Pipeline

---

## 1. Core Safety & Control Philosophy

ActionFlow AI is **not** an unconstrained autonomous bot.
1. The AI model never executes database writes, never invokes tools directly, and never sends external communications.
2. Every AI output is treated as **untrusted text**, parsed into strict Pydantic schemas, checked by deterministic date/confidence rules, and held in `awaiting_approval` until the authenticated user explicitly approves or rejects each suggestion.

---

## 2. Agent State Machine

```mermaid
stateDiagram-v2
    [*] --> received : User submits text
    received --> processing : Normalize + enrich context
    processing --> failed : Provider error / invalid schema
    processing --> suggestions_ready : Validated tasks extracted
    suggestions_ready --> awaiting_approval : Suggestions persisted (pending user)
    suggestions_ready --> completed : 0 actionable tasks detected
    awaiting_approval --> approved : All/selected suggestions approved
    awaiting_approval --> rejected : All suggestions rejected
    approved --> executing : ToolRegistry runs approved tools
    executing --> completed : All approved tools succeeded
    executing --> failed : Tool execution failed
```

---

## 3. End-to-End 10-Step Agent Workflow

```mermaid
flowchart LR
    A["1. Input"] --> B["2. Input Normalization"]
    B --> C["3. Context Processing (User TZ + Current Date)"]
    C --> D["4. AI Extraction (AIProvider)"]
    D --> E["5. Structured Pydantic Validation"]
    E --> F["6. Action Planning (Map to Tools)"]
    F --> G["7. User Approval Gate"]
    G -->|"Approve / Edit"| H["8. Idempotent Tool Execution"]
    G -->|"Reject"| X["Mark Rejected + Audit"]
    H --> I["9. PostgreSQL Update (via Services)"]
    I --> J["10. Execution History & Audit Log"]
```

### Step Breakdown
1. **Input Handler:** Accepts `input_text` (`1..10,000` chars) and creates an `agent_sessions` row in state `received`.
2. **Input Normalization:** Trims whitespace, strips unsafe control characters, computes `input_hash` (SHA-256).
3. **Context Processor:** Loads `user.timezone` (e.g., `Asia/Kolkata`) and computes `reference_date` + day-of-week (`2026-12-01`, Tuesday) in that timezone.
4. **AI Extraction (`AIProvider`):** Sends prompt + context to configured provider (`mock`, `local`, or `cloud`).
5. **Structured Validation:**
   - Parses raw response into `AIExtractionEnvelope` via Pydantic v2.
   - Verifies `priority` in `{low, medium, high}`.
   - Checks `due_date`: if non-null, validates ISO `YYYY-MM-DD`; checks `due_date_confidence`. If confidence `< 0.70` or date expression was ambiguous (e.g., *"sometime next week"*, *"early next month"*), forces `due_date = null`, `requires_clarification = true`, and sets `clarification_question`.
   - **Rule:** Never invent deadlines. Ordinary statements with no actionable intent (e.g., *"Had coffee with Sam today"*) yield `tasks: []`.
6. **Action Planner:** Maps each validated extraction to a registered tool (`create_task` by default for new actions; `schedule_reminder` when explicit reminder time is requested; `complete_task` / `update_task` / `delete_task` only when referencing explicit actions). Persists `agent_suggestions` and transitions session to `awaiting_approval`.
7. **User Approval Service:** Waits for explicit API calls (`approve` with optional `edited_payload`, or `reject`). `delete_task` requires `confirm_destructive = true`.
8. **Tool Executor:** Checks `idempotency_key` (`approve:{suggestion_id}`). Runs the matching tool from `ToolRegistry`, verifying `user_id` ownership and input schema.
9. **Database Update:** Tool delegates exclusively to application `TaskService` / `ReminderService` (never raw SQL by LLM).
10. **Audit Service:** Writes `agent_executions` and sanitized `audit_logs` records.

---

## 4. AI Provider Abstraction

```python
class AIProvider(Protocol):
    name: str
    async def extract_actions(
        self,
        *,
        input_text: str,
        user_timezone: str,
        reference_date: date,
    ) -> AIExtractionEnvelope: ...
```

- **A. `MockAIProvider` (Default in v1):** Zero-cost, deterministic rule/NLP parser supporting:
  - Multi-clause splitting (`and`, commas, newlines, bullet points)
  - Relative date resolution (`today`, `tomorrow`, weekdays like `Friday` / `next Monday` anchored to `reference_date` in `user_timezone`)
  - Priority keyword cues (`urgent`, `ASAP`, `critical`, `by Friday` -> `high`; standard actions -> `medium`; `whenever`, `maybe`, `low priority` -> `low`)
  - Ambiguity detection (`soon`, `next week`, `later`, `TBD` -> `due_date = null`, `requires_clarification = true`)
  - Non-actionable statement filtering (status updates/greetings return `tasks: []`)
  - Simulated malformed-output mode (for testing validator resilience)
- **B. `LocalOllamaProvider` (Optional):** Calls local Ollama HTTP endpoint with `format="json"` schema instructions.
- **C. `CloudAIProvider` (Optional, Off by Default):** OpenAI/Gemini/Anthropic adapter enabled strictly via `AI_PROVIDER=cloud` + server `.env` key (never called without explicit user approval).

---

## 5. Structured Extraction Schema (Pydantic Contract)

```json
{
  "summary": "Three actions identified",
  "tasks": [
    {
      "title": "Finish website homepage",
      "description": "Complete the homepage work",
      "priority": "high",
      "due_date": "2026-12-04",
      "due_date_confidence": 0.94,
      "source_text": "finish the homepage by Friday",
      "requires_clarification": false,
      "clarification_question": null,
      "suggested_tool": "create_task",
      "confidence": 0.96
    }
  ]
}
```

---

## 6. Initial Tool Registry (v1)

Every tool implements `BaseTool` with: `name`, `InputModel` (Pydantic), `requires_confirmation` flag, `execute(user_id, validated_input) -> ToolResult`, error handling, and audit hook.

| Tool Name | Input Schema | Destructive / Confirmation | Execution Result |
| :--- | :--- | :--- | :--- |
| `create_task` | `title, description?, priority, due_date?, source_session_id` | Standard approval | `{ "task_id": "uuid" }` |
| `update_task` | `task_id, title?, description?, priority?, due_date?, status?` | Standard approval | `{ "task_id": "uuid", "updated_fields": [...] }` |
| `complete_task` | `task_id` | Standard approval | `{ "task_id": "uuid", "completed_at": "iso" }` |
| `delete_task` | `task_id, confirm_destructive: true` | **Explicit confirmation required** | `{ "task_id": "uuid", "deleted": true }` |
| `schedule_reminder` | `task_id, scheduled_at, channel` | Standard approval | `{ "reminder_id": "uuid", "scheduled_at": "iso" }` |
| `list_tasks` | `status?, priority?, limit?` | Read-only (no mutation) | `{ "count": int, "task_ids": [...] }` |
