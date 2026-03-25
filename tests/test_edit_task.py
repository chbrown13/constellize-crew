"""Tests for edit-task: update_task() and CLI edit command."""

import json

import pytest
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


# === update_task() tests ===


def test_update_task_changes_specified_field(
    tmp_path, monkeypatch
) -> None:
    """update_task updates only the given fields."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Original", notes="Keep me")
    _write(data_dir, [task])

    from crew.config import update_task

    result = update_task(task["id"], priority="high")

    assert result is not None
    assert result["priority"] == "high"
    assert result["notes"] == "Keep me"
    assert result["title"] == "Original"


def test_update_task_preserves_unspecified_fields(
    tmp_path, monkeypatch
) -> None:
    """update_task does not alter fields not in **fields."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", priority="low", tags=["work"])
    _write(data_dir, [task])

    from crew.config import update_task

    update_task(task["id"], notes="New note")

    saved = _read(data_dir)
    assert saved[0]["priority"] == "low"
    assert saved[0]["tags"] == ["work"]
    assert saved[0]["notes"] == "New note"


def test_update_task_returns_none_for_missing_id(
    tmp_path, monkeypatch
) -> None:
    """update_task returns None when ID is not found."""
    data_dir = _setup(tmp_path, monkeypatch)
    _write(data_dir, [{"id": "aaa", "title": "X", "status": "todo"}])

    from crew.config import update_task

    result = update_task("zzz", title="New")

    assert result is None
    saved = _read(data_dir)
    assert saved[0]["title"] == "X"


def test_update_task_validates_field_keys(
    tmp_path, monkeypatch
) -> None:
    """update_task raises ValueError for unknown field names."""
    _setup(tmp_path, monkeypatch)

    from crew.config import update_task

    with pytest.raises(ValueError, match="Unknown task fields: foo"):
        update_task("any-id", foo="bar")


def test_update_task_validates_multiple_invalid_keys(
    tmp_path, monkeypatch
) -> None:
    """update_task error lists all unknown fields."""
    _setup(tmp_path, monkeypatch)

    from crew.config import update_task

    with pytest.raises(ValueError, match="baz.*foo|foo.*baz"):
        update_task("any-id", foo="x", baz="y")


def test_update_task_allows_all_valid_keys(
    tmp_path, monkeypatch
) -> None:
    """update_task accepts all Task TypedDict field names."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test")
    _write(data_dir, [task])

    from crew.config import update_task

    result = update_task(
        task["id"],
        title="New",
        status="done",
        priority="high",
        notes="N",
        due_date="2026-04-01",
        tags=["a"],
        agent_output="output",
    )

    assert result is not None
    assert result["title"] == "New"
    assert result["status"] == "done"
    assert result["agent_output"] == "output"


def test_update_task_can_set_field_to_none(
    tmp_path, monkeypatch
) -> None:
    """update_task can clear a field by setting it to None."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", priority="high")
    _write(data_dir, [task])

    from crew.config import update_task

    result = update_task(task["id"], priority=None)

    assert result["priority"] is None


# === CLI edit command tests ===


def test_cli_edit_updates_priority(tmp_path, monkeypatch) -> None:
    """crew edit ID --priority high updates the priority."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test")
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(main, ["edit", task["id"], "-p", "high"])

    assert result.exit_code == 0
    assert "Updated: Test" in result.output
    saved = _read(data_dir)
    assert saved[0]["priority"] == "high"


def test_cli_edit_with_all_flags(tmp_path, monkeypatch) -> None:
    """crew edit with all flags updates all fields."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Old")
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(main, [
        "edit", task["id"],
        "--title", "New",
        "-p", "high",
        "-n", "Notes",
        "-d", "2026-04-01",
        "-t", "a,b",
        "-s", "done",
    ])

    assert result.exit_code == 0
    saved = _read(data_dir)
    t = saved[0]
    assert t["title"] == "New"
    assert t["priority"] == "high"
    assert t["notes"] == "Notes"
    assert t["due_date"] == "2026-04-01"
    assert t["tags"] == ["a", "b"]
    assert t["status"] == "done"


def test_cli_edit_nonexistent_id(tmp_path, monkeypatch) -> None:
    """crew edit with nonexistent ID prints error and exits 1."""
    _setup(tmp_path, monkeypatch)

    runner = CliRunner()
    result = runner.invoke(main, ["edit", "xyz", "--title", "New"])

    assert result.exit_code == 1
    assert "No task with ID 'xyz'" in result.output


def test_cli_edit_no_flags(tmp_path, monkeypatch) -> None:
    """crew edit ID with no flags prints 'No changes specified.'"""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test")
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(main, ["edit", task["id"]])

    assert result.exit_code == 0
    assert "No changes specified." in result.output


def test_cli_edit_empty_title_rejected(tmp_path, monkeypatch) -> None:
    """crew edit ID --title '' is rejected with error."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test")
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(main, ["edit", task["id"], "--title", ""])

    assert result.exit_code == 1
    assert "Title cannot be empty" in result.output


def test_cli_edit_priority_none_clears(tmp_path, monkeypatch) -> None:
    """crew edit --priority none clears the priority."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", priority="high")
    _write(data_dir, [task])

    runner = CliRunner()
    runner.invoke(main, ["edit", task["id"], "-p", "none"])

    saved = _read(data_dir)
    assert saved[0]["priority"] is None


def test_cli_edit_due_date_none_clears(tmp_path, monkeypatch) -> None:
    """crew edit --due-date none clears the due date."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", due_date="2026-04-01")
    _write(data_dir, [task])

    runner = CliRunner()
    runner.invoke(main, ["edit", task["id"], "-d", "none"])

    saved = _read(data_dir)
    assert saved[0]["due_date"] is None


def test_cli_edit_tags_replaces(tmp_path, monkeypatch) -> None:
    """crew edit --tags replaces all tags."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", tags=["old"])
    _write(data_dir, [task])

    runner = CliRunner()
    runner.invoke(main, ["edit", task["id"], "-t", "new,updated"])

    saved = _read(data_dir)
    assert saved[0]["tags"] == ["new", "updated"]


def test_cli_edit_add_tag(tmp_path, monkeypatch) -> None:
    """crew edit --add-tag appends a tag."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", tags=["work"])
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(
        main, ["edit", task["id"], "--add-tag", "urgent"]
    )

    assert result.exit_code == 0
    saved = _read(data_dir)
    assert saved[0]["tags"] == ["work", "urgent"]


def test_cli_edit_remove_tag(tmp_path, monkeypatch) -> None:
    """crew edit --remove-tag removes a tag."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", tags=["work", "urgent"])
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(
        main, ["edit", task["id"], "--remove-tag", "urgent"]
    )

    assert result.exit_code == 0
    saved = _read(data_dir)
    assert saved[0]["tags"] == ["work"]


def test_cli_edit_tags_wins_over_add_tag(
    tmp_path, monkeypatch
) -> None:
    """--tags takes precedence over --add-tag."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", tags=["old"])
    _write(data_dir, [task])

    runner = CliRunner()
    runner.invoke(
        main,
        ["edit", task["id"], "-t", "new", "--add-tag", "extra"],
    )

    saved = _read(data_dir)
    assert saved[0]["tags"] == ["new"]


def test_cli_edit_add_tag_deduplicates(
    tmp_path, monkeypatch
) -> None:
    """--add-tag does not add a duplicate tag."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", tags=["work"])
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(
        main, ["edit", task["id"], "--add-tag", "work"]
    )

    assert result.exit_code == 0
    assert "No changes specified." in result.output


def test_cli_edit_remove_tag_missing_is_noop(
    tmp_path, monkeypatch
) -> None:
    """--remove-tag with nonexistent tag is a no-op."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test", tags=["work"])
    _write(data_dir, [task])

    runner = CliRunner()
    result = runner.invoke(
        main, ["edit", task["id"], "--remove-tag", "absent"]
    )

    assert result.exit_code == 0
    assert "No changes specified." in result.output


def test_cli_edit_status_change(tmp_path, monkeypatch) -> None:
    """crew edit --status done changes the status."""
    data_dir = _setup(tmp_path, monkeypatch)
    task = create_task("Test")
    _write(data_dir, [task])

    runner = CliRunner()
    runner.invoke(main, ["edit", task["id"], "-s", "done"])

    saved = _read(data_dir)
    assert saved[0]["status"] == "done"


def test_cli_edit_preserves_other_tasks(
    tmp_path, monkeypatch
) -> None:
    """Editing one task does not affect others."""
    data_dir = _setup(tmp_path, monkeypatch)
    t1 = create_task("Keep")
    t2 = create_task("Edit me")
    _write(data_dir, [t1, t2])

    runner = CliRunner()
    runner.invoke(main, ["edit", t2["id"], "--title", "Edited"])

    saved = _read(data_dir)
    assert saved[0]["title"] == "Keep"
    assert saved[1]["title"] == "Edited"
