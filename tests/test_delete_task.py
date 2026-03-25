"""Tests for the delete-task feature: delete_task() and CLI delete command."""

import json

from click.testing import CliRunner

from crew.cli import main
from crew.models import create_task

# === delete_task() unit tests ===


def _setup_tasks(tmp_path, monkeypatch):
    """Helper: set up XDG dirs and return (data_dir, tasks list)."""
    data_dir = tmp_path / "crew"
    config_dir = tmp_path / "config"
    data_dir.mkdir(parents=True)
    config_dir.mkdir(parents=True)
    monkeypatch.setattr("crew.config.get_data_dir", lambda: data_dir)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: config_dir)
    return data_dir


def _write_tasks(data_dir, tasks):
    """Helper: write tasks list to tasks.json."""
    (data_dir / "tasks.json").write_text(json.dumps(tasks))


def _read_tasks(data_dir):
    """Helper: read tasks list from tasks.json."""
    return json.loads((data_dir / "tasks.json").read_text())


def test_delete_task_removes_matching_task(tmp_path, monkeypatch) -> None:
    """delete_task removes the task with the given ID and saves."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    tasks = [
        {"id": "aaa", "title": "Keep me", "status": "todo"},
        {"id": "bbb", "title": "Delete me", "status": "todo"},
    ]
    _write_tasks(data_dir, tasks)

    from crew.config import delete_task

    result = delete_task("bbb")

    assert result is not None
    assert result["id"] == "bbb"
    assert result["title"] == "Delete me"
    saved = _read_tasks(data_dir)
    assert len(saved) == 1
    assert saved[0]["id"] == "aaa"


def test_delete_task_returns_none_for_missing_id(
    tmp_path, monkeypatch
) -> None:
    """delete_task returns None when no task has the given ID."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    tasks = [{"id": "aaa", "title": "Only task", "status": "todo"}]
    _write_tasks(data_dir, tasks)

    from crew.config import delete_task

    result = delete_task("zzz")

    assert result is None
    saved = _read_tasks(data_dir)
    assert len(saved) == 1


def test_delete_task_returns_none_when_no_file(
    tmp_path, monkeypatch
) -> None:
    """delete_task returns None when tasks.json doesn't exist."""
    _setup_tasks(tmp_path, monkeypatch)

    from crew.config import delete_task

    result = delete_task("xyz")
    assert result is None


def test_delete_task_removes_only_first_match(
    tmp_path, monkeypatch
) -> None:
    """delete_task removes only the first task matching the ID."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    tasks = [
        {"id": "dup", "title": "First", "status": "todo"},
        {"id": "dup", "title": "Second", "status": "todo"},
    ]
    _write_tasks(data_dir, tasks)

    from crew.config import delete_task

    result = delete_task("dup")

    assert result["title"] == "First"
    saved = _read_tasks(data_dir)
    assert len(saved) == 1
    assert saved[0]["title"] == "Second"


# === CLI delete command tests ===


def test_cli_delete_with_confirm_yes(tmp_path, monkeypatch) -> None:
    """crew delete ID with 'y' confirmation removes the task."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    task = create_task("Buy milk")
    task_id = task["id"]
    _write_tasks(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(main, ["delete", task_id], input="y\n")

    assert result.exit_code == 0
    assert "Delete 'Buy milk'?" in result.output
    assert f"Deleted: Buy milk [{task_id}]" in result.output
    saved = _read_tasks(data_dir)
    assert len(saved) == 0


def test_cli_delete_with_confirm_no(tmp_path, monkeypatch) -> None:
    """crew delete ID with 'N' confirmation cancels deletion."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    task = create_task("Buy milk")
    task_id = task["id"]
    _write_tasks(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(main, ["delete", task_id], input="N\n")

    assert result.exit_code == 0
    assert "Cancelled." in result.output
    saved = _read_tasks(data_dir)
    assert len(saved) == 1


def test_cli_delete_with_yes_flag_skips_confirm(
    tmp_path, monkeypatch
) -> None:
    """crew delete ID --yes deletes without prompting."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    task = create_task("Buy milk")
    task_id = task["id"]
    _write_tasks(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(main, ["delete", task_id, "--yes"])

    assert result.exit_code == 0
    assert "Delete 'Buy milk'?" not in result.output
    assert f"Deleted: Buy milk [{task_id}]" in result.output
    saved = _read_tasks(data_dir)
    assert len(saved) == 0


def test_cli_delete_with_y_short_flag(tmp_path, monkeypatch) -> None:
    """crew delete ID -y deletes without prompting."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    task = create_task("Buy milk")
    task_id = task["id"]
    _write_tasks(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(main, ["delete", task_id, "-y"])

    assert result.exit_code == 0
    assert f"Deleted: Buy milk [{task_id}]" in result.output
    saved = _read_tasks(data_dir)
    assert len(saved) == 0


def test_cli_delete_nonexistent_id_shows_error(
    tmp_path, monkeypatch
) -> None:
    """crew delete with nonexistent ID prints error and exits 1."""
    _setup_tasks(tmp_path, monkeypatch)

    runner = CliRunner()
    result = runner.invoke(main, ["delete", "xyz"])

    assert result.exit_code == 1
    assert "No task with ID 'xyz'" in result.output


def test_cli_delete_shows_title_in_prompt(tmp_path, monkeypatch) -> None:
    """The confirmation prompt includes the task title."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    task = create_task("Important meeting")
    _write_tasks(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(
        main, ["delete", task["id"]], input="N\n"
    )

    assert "Delete 'Important meeting'?" in result.output


def test_cli_delete_default_is_no(tmp_path, monkeypatch) -> None:
    """Pressing Enter without input defaults to No (cancel)."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    task = create_task("Keep me")
    _write_tasks(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(main, ["delete", task["id"]], input="\n")

    assert result.exit_code == 0
    assert "Cancelled." in result.output
    saved = _read_tasks(data_dir)
    assert len(saved) == 1


def test_cli_delete_preserves_other_tasks(tmp_path, monkeypatch) -> None:
    """Deleting one task preserves the others."""
    data_dir = _setup_tasks(tmp_path, monkeypatch)
    t1 = create_task("Keep me")
    t2 = create_task("Delete me")
    _write_tasks(data_dir, [t1, t2])

    runner = CliRunner()
    runner.invoke(main, ["delete", t2["id"], "-y"])

    saved = _read_tasks(data_dir)
    assert len(saved) == 1
    assert saved[0]["id"] == t1["id"]
