"""Tests for the add-task feature: create_task(), add_task(), and CLI add command."""

import json

import pytest
from click.testing import CliRunner

from crew.cli import main
from crew.models import create_task

# === create_task() unit tests ===


def test_create_task_returns_task_with_defaults() -> None:
    """A task created with only a title has sensible defaults."""
    task = create_task("Buy groceries")
    assert task["title"] == "Buy groceries"
    assert task["status"] == "todo"
    assert task["priority"] is None
    assert task["notes"] == ""
    assert task["due_date"] is None
    assert task["tags"] == []
    assert task["agent_output"] is None
    assert len(task["id"]) == 8
    assert task["created_at"]  # non-empty ISO string


def test_create_task_with_all_options() -> None:
    """All optional parameters are stored correctly."""
    task = create_task(
        "Deploy v2",
        priority="high",
        notes="Needs QA",
        due_date="2026-04-01",
        tags=["ops", "release"],
    )
    assert task["title"] == "Deploy v2"
    assert task["priority"] == "high"
    assert task["notes"] == "Needs QA"
    assert task["due_date"] == "2026-04-01"
    assert task["tags"] == ["ops", "release"]


def test_create_task_strips_whitespace_from_title() -> None:
    """Leading/trailing whitespace is stripped from the title."""
    task = create_task("  spaced out  ")
    assert task["title"] == "spaced out"


def test_create_task_empty_title_raises_valueerror() -> None:
    """Empty title raises ValueError with specific message."""
    with pytest.raises(ValueError, match="Task title cannot be empty."):
        create_task("")


def test_create_task_whitespace_title_raises_valueerror() -> None:
    """Whitespace-only title raises ValueError."""
    with pytest.raises(ValueError, match="Task title cannot be empty."):
        create_task("   ")


def test_create_task_tags_from_comma_string() -> None:
    """Comma-separated string tags are parsed into a list."""
    task = create_task("Test", tags="backend,auth")
    assert task["tags"] == ["backend", "auth"]


def test_create_task_tags_messy_string_cleaned() -> None:
    """Extra commas, whitespace, and empty segments are stripped from tag strings."""
    task = create_task("Test", tags="ops,,release, ,urgent")
    assert task["tags"] == ["ops", "release", "urgent"]


def test_create_task_tags_from_list_passthrough() -> None:
    """List tags are passed through unchanged."""
    task = create_task("Test", tags=["a", "b"])
    assert task["tags"] == ["a", "b"]


def test_create_task_tags_none_defaults_to_empty_list() -> None:
    """None tags default to empty list."""
    task = create_task("Test", tags=None)
    assert task["tags"] == []


def test_create_task_generates_unique_ids() -> None:
    """Two tasks get different IDs."""
    t1 = create_task("Task 1")
    t2 = create_task("Task 2")
    assert t1["id"] != t2["id"]


def test_create_task_id_is_8_hex_chars() -> None:
    """Task ID is 8 hex characters."""
    task = create_task("Test")
    assert len(task["id"]) == 8
    int(task["id"], 16)  # should not raise


def test_create_task_created_at_is_utc_iso() -> None:
    """created_at is an ISO format UTC timestamp."""
    from datetime import datetime

    task = create_task("Test")
    dt = datetime.fromisoformat(task["created_at"])
    assert dt.tzinfo is not None  # timezone-aware


def test_create_task_conforms_to_task_typeddict() -> None:
    """The returned dict has all Task TypedDict keys."""
    task = create_task("Test")
    expected_keys = {
        "id", "title", "status", "priority", "notes",
        "due_date", "tags", "agent_output", "created_at",
    }
    assert set(task.keys()) == expected_keys


# === add_task() persistence tests ===


def test_add_task_creates_file_when_none_exists(tmp_path, monkeypatch) -> None:
    """add_task creates tasks.json when it doesn't exist."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    from crew.config import add_task

    task = create_task("First task")
    add_task(task)

    tasks_path = data_dir / "tasks.json"
    assert tasks_path.exists()
    tasks = json.loads(tasks_path.read_text())
    assert len(tasks) == 1
    assert tasks[0]["title"] == "First task"


def test_add_task_appends_to_existing_tasks(tmp_path, monkeypatch) -> None:
    """add_task preserves existing tasks and appends the new one."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    data_dir.mkdir(parents=True)
    config_dir.mkdir(parents=True)
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    existing = [{"id": "old1", "title": "Existing", "status": "todo"}]
    (data_dir / "tasks.json").write_text(json.dumps(existing))

    from crew.config import add_task

    task = create_task("New task")
    add_task(task)

    tasks = json.loads((data_dir / "tasks.json").read_text())
    assert len(tasks) == 2
    assert tasks[0]["title"] == "Existing"
    assert tasks[1]["title"] == "New task"


# === CLI add command tests ===


def test_cli_add_basic_title(tmp_path, monkeypatch) -> None:
    """crew add 'title' creates a task and prints confirmation."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    runner = CliRunner()
    result = runner.invoke(main, ["add", "Buy milk"])

    assert result.exit_code == 0
    assert "Added: Buy milk" in result.output
    assert "[" in result.output  # ID in brackets

    tasks = json.loads((data_dir / "tasks.json").read_text())
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Buy milk"
    assert tasks[0]["status"] == "todo"


def test_cli_add_with_all_options(tmp_path, monkeypatch) -> None:
    """crew add with all flags stores all fields."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    runner = CliRunner()
    result = runner.invoke(
        main,
        [
            "add", "Deploy v2", "-p", "high",
            "-n", "Needs QA", "-d", "2026-04-01",
            "-t", "ops,release",
        ],
    )

    assert result.exit_code == 0
    tasks = json.loads((data_dir / "tasks.json").read_text())
    task = tasks[0]
    assert task["priority"] == "high"
    assert task["notes"] == "Needs QA"
    assert task["due_date"] == "2026-04-01"
    assert task["tags"] == ["ops", "release"]


def test_cli_add_empty_title_shows_error(tmp_path, monkeypatch) -> None:
    """crew add '' prints an error and exits with code 1."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    runner = CliRunner()
    result = runner.invoke(main, ["add", ""])

    assert result.exit_code == 1
    assert "Task title cannot be empty" in result.output


def test_cli_add_invalid_priority_rejected() -> None:
    """crew add with invalid priority shows Click usage error."""
    runner = CliRunner()
    result = runner.invoke(main, ["add", "Test", "-p", "critical"])

    assert result.exit_code != 0
    assert "Invalid value" in result.output or "invalid choice" in result.output.lower()


def test_cli_add_no_priority_omits_key(tmp_path, monkeypatch) -> None:
    """When --priority is not given, priority is None in the saved task."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    runner = CliRunner()
    runner.invoke(main, ["add", "No priority"])

    tasks = json.loads((data_dir / "tasks.json").read_text())
    assert tasks[0]["priority"] is None


# === Adversarial edge cases ===


def test_create_task_tags_all_commas_returns_empty_list() -> None:
    """A tags string of only commas produces an empty list."""
    task = create_task("Test", tags=",,,")
    assert task["tags"] == []


def test_create_task_tags_empty_string_returns_empty_list() -> None:
    """An empty tags string produces an empty list."""
    task = create_task("Test", tags="")
    assert task["tags"] == []


def test_cli_add_whitespace_title_shows_error(tmp_path, monkeypatch) -> None:
    """crew add with whitespace-only title prints error and exits 1."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    runner = CliRunner()
    result = runner.invoke(main, ["add", "   "])

    assert result.exit_code == 1
    assert "Task title cannot be empty" in result.output


def test_cli_add_multiple_tasks_accumulate(tmp_path, monkeypatch) -> None:
    """Running add twice results in two tasks in the file."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)

    runner = CliRunner()
    runner.invoke(main, ["add", "Task 1"])
    runner.invoke(main, ["add", "Task 2"])

    tasks = json.loads((data_dir / "tasks.json").read_text())
    assert len(tasks) == 2
    assert tasks[0]["title"] == "Task 1"
    assert tasks[1]["title"] == "Task 2"
