from __future__ import annotations

from app.core.exceptions import BadRequestError
from app.tools.base import BaseTool
from app.tools.task_tools import (
    CompleteTaskTool,
    CreateTaskTool,
    DeleteTaskTool,
    ListTasksTool,
    ScheduleReminderTool,
    UpdateTaskTool,
)


class ToolRegistry:
    """Whitelist registry of tools available to the controlled agent executor."""

    def __init__(self) -> None:
        tools: list[BaseTool] = [
            CreateTaskTool(),
            UpdateTaskTool(),
            CompleteTaskTool(),
            DeleteTaskTool(),
            ScheduleReminderTool(),
            ListTasksTool(),
        ]
        self._tools: dict[str, BaseTool] = {tool.name: tool for tool in tools}

    def get(self, name: str) -> BaseTool:
        tool = self._tools.get(name)
        if not tool:
            raise BadRequestError(f"Tool '{name}' is not registered", code="UNKNOWN_TOOL")
        return tool


tool_registry = ToolRegistry()
