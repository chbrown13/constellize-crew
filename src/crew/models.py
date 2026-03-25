"""Task model for crew."""

import uuid
from datetime import UTC, datetime
from typing import TypedDict


class Task(TypedDict, total=False):
    """A crew task."""

    id: str
    title: str
    status: str  # "todo" | "done"
    priority: str | None  # "high" | "medium" | "low" | None
    notes: str
    due_date: str | None
    tags: list[str]
    agent_output: str | None
    created_at: str


def status_glyph(task: Task) -> str:
    """Return the display glyph for a task's status."""
    return "✓" if task.get("status") == "done" else "○"


def create_task(
    title: str,
    priority: str | None = None,
    notes: str = "",
    due_date: str | None = None,
    tags: str | list[str] | None = None,
) -> Task:
    """Create a new task with sensible defaults.

    Args:
        tags: A list of strings, a comma-separated string, or None.
              Comma-separated strings are split and empty segments are stripped.

    Raises:
        ValueError: If title is empty or whitespace-only.
    """
    title = title.strip()
    if not title:
        raise ValueError("Task title cannot be empty.")
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    return Task(
        id=uuid.uuid4().hex[:8],
        title=title,
        status="todo",
        priority=priority,
        notes=notes,
        due_date=due_date,
        tags=tags or [],
        agent_output=None,
        created_at=datetime.now(UTC).isoformat(),
    )
