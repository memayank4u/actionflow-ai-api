from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from app.agents.providers.mock_provider import MockAIProvider
from app.agents.validator import validate_extraction

CORPUS_PATH = Path(__file__).parent / "fixtures" / "synthetic_messages.json"
CORPUS = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
REF_DATE = date(2026, 12, 1)  # Tuesday


def test_synthetic_corpus_has_at_least_50_messages() -> None:
    assert len(CORPUS) >= 50


@pytest.mark.parametrize("case", CORPUS, ids=[f"msg_{c['id']}_{c['category']}" for c in CORPUS])
def test_synthetic_message_extraction(case: dict) -> None:
    provider = MockAIProvider()
    envelope = validate_extraction(
        provider.extract_actions(
            input_text=case["text"],
            user_timezone="Asia/Kolkata",
            reference_date=REF_DATE,
        )
    )
    tasks = envelope.tasks
    assert len(tasks) >= case["min_tasks"], f"Case {case['id']} returned too few tasks: {tasks}"
    assert len(tasks) <= case["max_tasks"], f"Case {case['id']} returned too many tasks: {tasks}"

    if "expect_due_date" in case:
        assert any(str(t.due_date) == case["expect_due_date"] for t in tasks)
    if case.get("expect_null_due_date"):
        assert all(t.due_date is None for t in tasks)
    if "expect_clarification" in case:
        assert any(t.requires_clarification for t in tasks) is case["expect_clarification"]
    if "expect_priority" in case:
        assert any(t.priority == case["expect_priority"] for t in tasks)
    if "expect_tool" in case:
        assert any(t.suggested_tool == case["expect_tool"] for t in tasks)
