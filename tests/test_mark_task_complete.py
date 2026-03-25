"""Tests for mark-task-complete: find_tasks(), toggle_task_status(), CLI done."""

import json

from click.testing import CliRunner

from crew.cli import main
from crew.models import create_task


def _setup(tmp_path, monkeypatch):
    """Helper: set up XDG dirs and return data_dir."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    data_dir.mkdir(parents=True)
    config_dir.mkdir(parents=True)
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)
    return data_dir


def _write(data_dir, tasks):
    (data_dir / "tasks.json").write_text(json.dumps(tasks))


def _read(data_dir):
    return json.loads((data_dir / "tasks.json").read_text())


# === find_tasks() tests ===


def test_find_tasks_by_id(tmp_path, monkeypatch) -> None:
    """find_tasks with task_id returns only the matching task."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [
        {"id": "aaa", "title": "First", "status": "todo"},
        {"id": "bbb", "title": "Second", "status": "todo"},
    ])

    from crew.config import find_tasks

    result = find_tasks(task_id="aaa")
    assert len(result) == 1
    assert result[0]["id"] == "aaa"


def test_find_tasks_by_title_substring(tmp_path, monkeypatch) -> None:
    """find_tasks with title returns tasks containing the substring."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [
        {"id": "aaa", "title": "Fix login bug", "status": "todo"},
        {"id": "bbb", "title": "Fix signup bug", "status": "todo"},
        {"id": "ccc", "title": "Add feature", "status": "todo"},
    ])

    from crew.config import find_tasks

    result = find_tasks(title="bug")
    assert len(result) == 2
    assert {r["id"] for r in result} == {"aaa", "bbb"}


def test_find_tasks_title_is_case_insensitive(
    tmp_path, monkeypatch
) -> None:
    """find_tasks title matching is case-insensitive."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [
        {"id": "aaa", "title": "Fix BUG", "status": "todo"},
    ])

    from crew.config import find_tasks

    result = find_tasks(title="bug")
    assert len(result) == 1


def test_find_tasks_no_match_returns_empty(
    tmp_path, monkeypatch
) -> None:
    """find_tasks returns empty list when no tasks match."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [
        {"id": "aaa", "title": "Unrelated", "status": "todo"},
    ])

    from crew.config import find_tasks

    result = find_tasks(title="nonexistent")
    assert result == []


def test_find_tasks_combines_id_and_title(
    tmp_path, monkeypatch
) -> None:
    """find_tasks with both filters uses AND logic."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [
        {"id": "aaa", "title": "Fix bug", "status": "todo"},
        {"id": "bbb", "title": "Fix bug", "status": "todo"},
    ])

    from crew.config import find_tasks

    result = find_tasks(task_id="aaa", title="bug")
    assert len(result) == 1
    assert result[0]["id"] == "aaa"


# === toggle_task_status() tests ===


def test_toggle_todo_to_done(tmp_path, monkeypatch) -> None:
    """toggle_task_status flips todo to done."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [
        {"id": "aaa", "title": "Test", "status": "todo"},
    ])

    from crew.config import toggle_task_status

    result = toggle_task_status("aaa")

    assert result is not None
    assert result["status"] == "done"
    saved = _read(data_dir)
    assert saved[0]["status"] == "done"


def test_toggle_done_to_todo(tmp_path, monkeypatch) -> None:
    """toggle_task_status flips done to todo."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [
        {"id": "aaa", "title": "Test", "status": "done"},
    ])

    from crew.config import toggle_task_status

    result = toggle_task_status("aaa")

    assert result is not None
    assert result["status"] == "todo"
    saved = _read(data_dir)
    assert saved[0]["status"] == "todo"


def test_toggle_returns_none_for_missing_id(
    tmp_path, monkeypatch
) -> None:
    """toggle_task_status returns None for nonexistent ID."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [
        {"id": "aaa", "title": "Test", "status": "todo"},
    ])

    from crew.config import toggle_task_status

    result = toggle_task_status("zzz")

    assert result is None
    saved = _read(data_dir)
    assert saved[0]["status"] == "todo"


def test_toggle_missing_status_field_becomes_todo(
    tmp_path, monkeypatch
) -> None:
    """Task with no status field gets toggled to todo (not-todo path)."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [{"id": "aaa", "title": "Legacy"}])

    from crew.config import toggle_task_status

    result = toggle_task_status("aaa")

    assert result is not None
    assert result["status"] == "todo"


def test_toggle_preserves_other_tasks(tmp_path, monkeypatch) -> None:
    """toggle_task_status only modifies the targeted task."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [
        {"id": "aaa", "title": "Toggle me", "status": "todo"},
        {"id": "bbb", "title": "Leave me", "status": "todo"},
    ])

    from crew.config import toggle_task_status

    toggle_task_status("aaa")

    saved = _read(data_dir)
    assert saved[0]["status"] == "done"
    assert saved[1]["status"] == "todo"


# === CLI done command tests ===


def test_cli_done_no_filters_shows_error() -> None:
    """crew done with no options prints error and exits 1."""
    runner = CliRunner()
    result = runner.invoke(main, ["done"])

    assert result.exit_code == 1
    assert "Provide --id or --title" in result.output


def test_cli_done_no_matches(tmp_path, monkeypatch) -> None:
    """crew done with non-matching filter shows 'no matches'."""
    _setup(tmp_path, monkeypatch)

    runner = CliRunner()
    result = runner.invoke(
        main, ["done", "--title", "nonexistent"]
    )

    assert result.exit_code == 0
    assert "No matching tasks found." in result.output


def test_cli_done_by_id_confirm_yes(tmp_path, monkeypatch) -> None:
    """crew done --id with 'y' toggles the task."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Buy milk")
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(
        main, ["done", "--id", task["id"]], input="y\n"
    )

    assert result.exit_code == 0
    assert "todo → done" in result.output
    assert "Toggled 1 task(s)." in result.output
    saved = _read(data_dir)
    assert saved[0]["status"] == "done"


def test_cli_done_by_id_confirm_no(tmp_path, monkeypatch) -> None:
    """crew done --id with 'N' does not toggle."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Buy milk")
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(
        main, ["done", "--id", task["id"]], input="N\n"
    )

    assert result.exit_code == 0
    assert "Toggled 0 task(s)." in result.output
    saved = _read(data_dir)
    assert saved[0]["status"] == "todo"


def test_cli_done_by_title_multiple_matches(
    tmp_path, monkeypatch
) -> None:
    """crew done --title with multiple matches prompts for each."""
    data_dir = _setup(tmp_path, monkeypatch)
    t1 = create_task("Fix bug A")
    t2 = create_task("Fix bug B")
    t3 = create_task("Add feature")
    _write(data_dir, [t1, t2, t3])

    runner = CliRunner()
    # Confirm first, decline second
    result = runner.invoke(
        main, ["done", "--title", "bug"], input="y\nN\n"
    )

    assert result.exit_code == 0
    assert "Toggled 1 task(s)." in result.output
    saved = _read(data_dir)
    toggled = [t for t in saved if t["status"] == "done"]
    assert len(toggled) == 1


def test_cli_done_toggle_done_back_to_todo(
    tmp_path, monkeypatch
) -> None:
    """crew done on an already-done task toggles it back to todo."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Already done")
    task["status"] = "done"
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(
        main, ["done", "--id", task["id"]], input="y\n"
    )

    assert result.exit_code == 0
    assert "done → todo" in result.output
    saved = _read(data_dir)
    assert saved[0]["status"] == "todo"


def test_cli_done_shows_summary(tmp_path, monkeypatch) -> None:
    """crew done always prints a summary line."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test")
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(
        main, ["done", "--id", task["id"]], input="y\n"
    )

    assert "Toggled 1 task(s)." in result.output
