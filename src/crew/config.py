"""XDG-compliant configuration and data directory management."""

import json
import tomllib
from pathlib import Path
from typing import Any

from xdg_base_dirs import xdg_config_home, xdg_data_home

APP_NAME = "crew"


def get_config_dir() -> Path:
    """Return the XDG config directory for crew."""
    return xdg_config_home() / APP_NAME


def get_data_dir() -> Path:
    """Return the XDG data directory for crew."""
    return xdg_data_home() / APP_NAME


def ensure_dirs() -> None:
    """Create config and data directories if they don't exist."""
    get_config_dir().mkdir(parents=True, exist_ok=True)
    get_data_dir().mkdir(parents=True, exist_ok=True)


def get_config_path() -> Path:
    """Return the path to the config file."""
    return get_config_dir() / "config.toml"


def get_tasks_path() -> Path:
    """Return the path to the tasks JSON file."""
    return get_data_dir() / "tasks.json"


def load_config() -> dict[str, Any]:
    """Load configuration from config.toml, returning defaults if missing."""
    config_path = get_config_path()
    if config_path.exists():
        with open(config_path, "rb") as f:
            return tomllib.load(f)
    return {}


def load_tasks() -> list[dict[str, Any]]:
    """Load tasks from the JSON data file."""
    tasks_path = get_tasks_path()
    if tasks_path.exists():
        with open(tasks_path) as f:
            return json.load(f)
    return []


def save_tasks(tasks: list[dict[str, Any]]) -> None:
    """Save tasks to the JSON data file."""
    ensure_dirs()
    tasks_path = get_tasks_path()
    with open(tasks_path, "w") as f:
        json.dump(tasks, f, indent=2)


def add_task(task: dict[str, Any]) -> None:
    """Append a task to the data file."""
    tasks = load_tasks()
    tasks.append(task)
    save_tasks(tasks)


def find_tasks(
    task_id: str | None = None, title: str | None = None
) -> list[dict[str, Any]]:
    """Find tasks matching optional ID and/or title substring filters.

    Filters are combined with AND logic. Title matching is case-insensitive.
    """
    tasks = load_tasks()
    results = tasks
    if task_id is not None:
        results = [t for t in results if t.get("id") == task_id]
    if title is not None:
        title_lower = title.lower()
        results = [
            t for t in results if title_lower in t.get("title", "").lower()
        ]
    return results


def toggle_task_status(task_id: str) -> dict[str, Any] | None:
    """Toggle a task's status between 'todo' and 'done'.

    Returns the updated task dict, or None if the ID was not found.
    """
    tasks = load_tasks()
    for task in tasks:
        if task.get("id") == task_id:
            task["status"] = (
                "done" if task.get("status") == "todo" else "todo"
            )
            save_tasks(tasks)
            return task
    return None


_TASK_FIELDS = frozenset(
    ("id", "title", "status", "priority", "notes",
     "due_date", "tags", "agent_output", "created_at")
)


def update_task(task_id: str, **fields: Any) -> dict[str, Any] | None:
    """Update fields on a task by ID. Returns updated task or None.

    Raises ValueError if any key is not a valid Task field.
    """
    invalid = set(fields) - _TASK_FIELDS
    if invalid:
        raise ValueError(
            f"Unknown task fields: {', '.join(sorted(invalid))}"
        )
    tasks = load_tasks()
    for task in tasks:
        if task.get("id") == task_id:
            for key, value in fields.items():
                task[key] = value
            save_tasks(tasks)
            return task
    return None


def delete_task(task_id: str) -> dict[str, Any] | None:
    """Remove a task by ID. Returns the deleted task, or None if not found."""
    tasks = load_tasks()
    for i, task in enumerate(tasks):
        if task.get("id") == task_id:
            deleted = tasks.pop(i)
            save_tasks(tasks)
            return deleted
    return None
