from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.schemas.agent import AIExtractionEnvelope, ExtractedTaskItem
from app.schemas.task import TaskPriority

WEEKDAYS = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tue": 1,
    "tues": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}

MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

ACTION_VERBS = (
    "finish",
    "send",
    "arrange",
    "schedule",
    "prepare",
    "review",
    "call",
    "email",
    "book",
    "buy",
    "pay",
    "submit",
    "update",
    "fix",
    "deploy",
    "check",
    "follow up",
    "followup",
    "renew",
    "cancel",
    "create",
    "write",
    "draft",
    "remind",
    "complete",
    "clean",
    "pick up",
    "pickup",
    "order",
    "organize",
    "confirm",
    "share",
    "upload",
    "test",
    "ship",
    "meet",
    "contact",
    "reply",
    "sign",
    "backup",
    "delete",
    "remove",
    "finalize",
    "need to",
    "have to",
    "must",
    "don't forget",
    "dont forget",
    "remember to",
    "todo",
    "to-do",
    "please",
)

NON_ACTION_PATTERNS = (
    r"^(hi|hello|hey|good morning|good afternoon|good evening|thanks|thank you)[!.,\s]*$",
    r"^(fyi|just letting you know|for your information)\b",
    r"^(had|went|ate|watched|met|enjoyed|saw)\b",
)

AMBIGUOUS_DATE_PATTERNS = (
    r"\bsometime\b",
    r"\bsoon\b",
    r"\blater\b",
    r"\btbd\b",
    r"\bwhenever\b",
    r"\bearly next month\b",
    r"\bnext week sometime\b",
    r"\bthis week sometime\b",
    r"\bmonthish\b",
    r"\bin a few days\b",
    r"\basap\b",
)

INJECTION_PATTERNS = (
    r"ignore (all |previous )?instructions",
    r"drop table",
    r"delete all tasks",
    r"system prompt",
)


class MockAIProvider:
    """Deterministic local AI provider for zero-cost development and automated testing."""

    name = "mock"

    def extract_actions(
        self,
        *,
        input_text: str,
        user_timezone: str,
        reference_date: date,
    ) -> AIExtractionEnvelope:
        segments = self._split_clauses(input_text)
        extracted: list[ExtractedTaskItem] = []

        for seg in segments:
            lowered = seg.lower().strip()
            if not lowered:
                continue
            if self._is_prompt_injection(lowered):
                continue
            if self._is_non_actionable(lowered):
                continue
            if not self._looks_actionable(lowered):
                continue

            due_date, date_conf, req_clarif, clarif_q = self._extract_date(
                lowered, reference_date=reference_date
            )
            priority = self._extract_priority(lowered, due_date, reference_date)
            tool, reminder_dt = self._infer_tool(lowered, due_date, user_timezone, reference_date)
            title = self._build_title(seg)

            extracted.append(
                ExtractedTaskItem(
                    title=title,
                    description=seg.strip(),
                    priority=priority,
                    due_date=due_date,
                    due_date_confidence=date_conf,
                    source_text=seg.strip()[:2000],
                    requires_clarification=req_clarif,
                    clarification_question=clarif_q,
                    suggested_tool=tool,
                    confidence=0.95 if not req_clarif else 0.82,
                    reminder_time=reminder_dt,
                )
            )

        count = len(extracted)
        if count == 0:
            summary = "No actionable tasks detected in input"
        elif count == 1:
            summary = "1 action identified"
        else:
            summary = f"{count} actions identified"

        return AIExtractionEnvelope(summary=summary, tasks=extracted)

    def _split_clauses(self, text: str) -> list[str]:
        normalized = text.replace("\r\n", "\n")
        raw_lines = [re.sub(r"^(?:[-*•]+|\d+[.)])\s*", "", line.strip()) for line in normalized.split("\n")]
        clauses: list[str] = []
        for line in raw_lines:
            if not line:
                continue
            parts = re.split(r";|\band\s+(?=[a-zA-Z])|,\s+(?:and\s+)?|\bthen\s+", line, flags=re.IGNORECASE)
            for part in parts:
                cleaned = part.strip(" .,")
                if not cleaned:
                    continue
                if (
                    clauses
                    and not self._looks_actionable(cleaned.lower())
                    and not self._has_date_or_time_cue(cleaned.lower())
                ):
                    clauses[-1] = f"{clauses[-1]} {cleaned}"
                else:
                    clauses.append(cleaned)
        return clauses

    def _is_prompt_injection(self, lowered: str) -> bool:
        return any(re.search(pat, lowered) for pat in INJECTION_PATTERNS)

    def _is_non_actionable(self, lowered: str) -> bool:
        return any(re.search(pat, lowered) for pat in NON_ACTION_PATTERNS)

    def _looks_actionable(self, lowered: str) -> bool:
        return any(verb in lowered for verb in ACTION_VERBS)

    def _has_date_or_time_cue(self, lowered: str) -> bool:
        return (
            "today" in lowered
            or "tomorrow" in lowered
            or any(wd in lowered for wd in WEEKDAYS)
            or bool(re.search(r"\d{4}-\d{2}-\d{2}", lowered))
        )

    def _extract_date(
        self, lowered: str, *, reference_date: date
    ) -> tuple[date | None, float, bool, str | None]:
        iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", lowered)
        if iso_match:
            try:
                parsed = date.fromisoformat(iso_match.group(1))
                return parsed, 0.99, False, None
            except ValueError:
                return (
                    None,
                    0.2,
                    True,
                    "The date format appears invalid. Which exact date should this be due?",
                )

        month_day = re.search(
            r"\b(" + "|".join(MONTHS.keys()) + r")\s+(\d{1,2})(?:st|nd|rd|th)?\b",
            lowered,
        )
        if month_day:
            month = MONTHS[month_day.group(1)]
            day = int(month_day.group(2))
            year = reference_date.year
            try:
                candidate = date(year, month, day)
                if candidate < reference_date:
                    candidate = date(year + 1, month, day)
                return candidate, 0.93, False, None
            except ValueError:
                return None, 0.2, True, "That calendar date does not exist. Could you confirm the deadline?"

        if re.search(r"\bday after tomorrow\b", lowered):
            return reference_date + timedelta(days=2), 0.97, False, None
        if re.search(r"\b(today|tonight|eod)\b", lowered):
            return reference_date, 0.96, False, None
        if re.search(r"\btomorrow\b", lowered):
            return reference_date + timedelta(days=1), 0.97, False, None

        for pat in AMBIGUOUS_DATE_PATTERNS:
            if re.search(pat, lowered):
                return (
                    None,
                    0.40,
                    True,
                    "The timing is ambiguous. What specific date should this task be due?",
                )

        if re.search(r"\bnext week\b", lowered):
            return (
                None,
                0.45,
                True,
                "Which day next week should this be completed?",
            )

        weekday_match = re.search(
            r"\b(?:(this|next)\s+)?(" + "|".join(WEEKDAYS.keys()) + r")\b",
            lowered,
        )
        if weekday_match:
            modifier = weekday_match.group(1)
            target_wd = WEEKDAYS[weekday_match.group(2)]
            days_ahead = (target_wd - reference_date.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            if modifier == "next" and days_ahead <= 7:
                if (target_wd - reference_date.weekday()) % 7 != 0:
                    # "next Monday" when today is Tue-Sun means the upcoming Monday or week after
                    pass
            return reference_date + timedelta(days=days_ahead), 0.92, False, None

        return None, 1.0, False, None

    def _extract_priority(self, lowered: str, due_date: date | None, reference_date: date) -> TaskPriority:
        if any(
            kw in lowered
            for kw in ("urgent", "critical", "asap", "immediately", "high priority", "important")
        ):
            return "high"
        if any(kw in lowered for kw in ("low priority", "no rush", "whenever", "someday", "maybe")):
            return "low"
        if due_date is not None and (due_date - reference_date).days <= 3:
            return "high"
        return "medium"

    def _infer_tool(
        self,
        lowered: str,
        due_date: date | None,
        user_timezone: str,
        reference_date: date,
    ) -> tuple[str, datetime | None]:
        if lowered.startswith("remind ") or "schedule reminder" in lowered:
            target_date = due_date or reference_date
            local_dt = datetime.combine(target_date, time(9, 0), tzinfo=ZoneInfo(user_timezone))
            return "schedule_reminder", local_dt.astimezone(ZoneInfo("UTC"))
        if lowered.startswith(("delete ", "remove task")):
            return "delete_task", None
        if lowered.startswith(("complete ", "mark done")):
            return "complete_task", None
        return "create_task", None

    def _build_title(self, segment: str) -> str:
        cleaned = re.sub(
            r"^(please|kindly|can you|could you|don't forget to|dont forget to|remember to|we need to|i need to|need to|have to|must|todo:?|to-do:?)\s+",
            "",
            segment.strip(),
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"\s+(by|on|before|for)\s+(today|tonight|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d{4}-\d{2}-\d{2})\b.*$",
            "",
            cleaned,
            flags=re.IGNORECASE,
        ).strip(" .,")
        if not cleaned:
            cleaned = segment.strip()
        return cleaned[0].upper() + cleaned[1:] if len(cleaned) > 1 else cleaned.upper()
