# Feature: Delete Task

**Status:** VERIFIED
**Date:** 2026-03-24
**Author:** Feature Architect (AI-assisted)

## Problem

Users can add tasks but cannot remove them. Once a task exists in `tasks.json`, the only way to delete it is to hand-edit the JSON file. A task manager without delete is incomplete — finished, mistaken, or irrelevant tasks accumulate indefinitely.

## Goals

- Users can delete tasks via CLI (`crew delete <id>`) with inline confirmation
- Users can delete tasks via TUI by pressing `d` on the highlighted task, with a confirm dialog
- Deleted tasks are removed from `tasks.json` immediately
- TUI task list updates in place after deletion; transitions to empty state if last task removed
- Test coverage on new code above 80%

## Non-Goals

- Bulk delete (delete multiple tasks at once)
- Undo/restore deleted tasks
- Soft delete or archive (task is permanently removed)
- Delete by title or pattern matching (ID only)
- Bulk delete or delete by pattern — ID only, one at a time

## User Stories

- As a developer, I want to run `crew delete <id>` so I can remove tasks that are no longer relevant.
- As a developer, I want to see the task title in the confirmation prompt so I know I'm deleting the right task.
- As a developer, I want to press `d` in the TUI to delete the highlighted task with a confirm dialog so I can clean up my list without leaving the interface.

## Design Approach

### Delete Helper (`src/crew/config.py`)

Add a `delete_task(task_id: str) -> dict[str, Any] | None` function:
- Loads tasks, finds the one matching `task_id`, removes it, saves the list
- Returns the deleted task dict, or `None` if no task with that ID exists
- Follows the same load-mutate-save pattern as `add_task()`

### CLI Command (`src/crew/cli.py`)

Add a `crew delete` command:
```
crew delete a1b2c3d4
crew delete a1b2c3d4 --yes   # skip confirmation (for scripts)
```
- `ID`: required positional argument (the 8-char hex task ID)
- `--yes / -y`: skip confirmation prompt (for scripting/pipelines)
- Looks up the task by ID first — if not found, prints error and exits with code 1
- Without `--yes`: shows the task title in the confirmation prompt: `Delete 'Buy milk'? [y/N]`
- Default is No (safe by default)
- On confirm (or `--yes`): calls `delete_task()`, prints `Deleted: Buy milk [a1b2c3d4]`
- On decline: prints `Cancelled.`

### TUI Confirm Screen (`src/crew/tui.py`)

`ConfirmDeleteScreen(ModalScreen[bool])` — a lightweight yes/no modal:
- Shows the task title: "Delete 'Buy milk'?"
- `y` or Enter to confirm (Enter = confirm, unlike CLI's default-no)
- `n` or Escape to cancel
- Dismisses with `True` or `False`

`CrewApp` gets a `d` keybinding that:
1. Reads the highlighted `TaskItem` from the `ListView`
2. If no item highlighted, does nothing
3. Pushes `ConfirmDeleteScreen` with the task title
4. On confirm: calls `delete_task()`, removes the widget, shows empty state if needed
5. On failure: shows "Failed to delete task" notification

### Data Flow

```
CLI path:
  crew delete a1b2c3d4 [--yes]
    → load_tasks() → find task by ID
    → if not found: error + exit 1
    → if --yes: skip prompt
    → else: click.confirm("Delete 'Buy milk'? [y/N]")
    → if no: "Cancelled."
    → if yes (or --yes): delete_task(id) → load + remove + save
    → "Deleted: Buy milk [a1b2c3d4]"

TUI path:
  press 'd' on highlighted task
    → read task_data from highlighted TaskItem
    → push ConfirmDeleteScreen(title)
    → user presses y/Enter or n/Escape
    → if confirmed:
        → delete_task(id)
        → item.remove()
        → if no TaskItems left: show #empty-state
    → if cancelled: do nothing
```

## Sample Implementation

```python
# === config.py — delete helper ===
def delete_task(task_id: str) -> dict[str, Any] | None:
    """Remove a task by ID. Returns the deleted task, or None if not found."""
    tasks = load_tasks()
    for i, task in enumerate(tasks):
        if task.get("id") == task_id:
            deleted = tasks.pop(i)
            save_tasks(tasks)
            return deleted
    return None


# === cli.py — delete command with inline confirmation ===
@main.command()
@click.argument("task_id", metavar="ID")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation.")
def delete(task_id: str, yes: bool) -> None:
    """Delete a task by ID."""
    from crew.config import delete_task, load_tasks

    tasks = load_tasks()
    target = next((t for t in tasks if t.get("id") == task_id), None)
    if target is None:
        click.echo(f"Error: No task with ID '{task_id}'.", err=True)
        raise SystemExit(1)

    title = target.get("title", "(untitled)")
    if not yes and not click.confirm(f"Delete '{title}'?", default=False):
        click.echo("Cancelled.")
        return

    delete_task(task_id)
    click.echo(f"Deleted: {title} [{task_id}]")


# === tui.py — confirm delete modal ===
class ConfirmDeleteScreen(ModalScreen[bool]):
    """Yes/no confirmation for task deletion."""

    BINDINGS = [
        ("y", "confirm", "Yes"),
        ("n", "cancel", "No"),
        ("escape", "cancel", "Cancel"),
    ]

    def __init__(self, title: str) -> None:
        super().__init__()
        self._task_title = title

    def compose(self) -> ComposeResult:
        yield Static(f"Delete '{self._task_title}'?", id="confirm-prompt")
        yield Static("[y] Yes  [n] No", id="confirm-options")

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)


# === CrewApp additions ===
# BINDINGS: ("d", "delete_task", "Delete")

def action_delete_task(self) -> None:
    list_view = self.query_one("#task-list", ListView)
    item = list_view.highlighted_child
    if not isinstance(item, TaskItem):
        return
    task_data = item.task_data
    title = task_data.get("title", "(untitled)")
    task_id = task_data.get("id", "")
    self.push_screen(
        ConfirmDeleteScreen(title),
        callback=lambda confirmed: self._on_delete_confirmed(
            confirmed, task_id, item
        ),
    )

def _on_delete_confirmed(self, confirmed: bool, task_id: str, item: TaskItem) -> None:
    if not confirmed:
        return
    from crew.config import delete_task
    try:
        delete_task(task_id)
    except OSError:
        self.notify("Failed to delete task", severity="error")
        return
    item.remove()
    if not self.query(TaskItem):
        self.query_one("#task-list").display = False
        self.query_one("#empty-state").display = True
```

## Edge Cases & Error Handling

### Task ID not found
- **Scenario**: User runs `crew delete xyz` but no task has that ID
- **Behavior**: CLI prints "Error: No task with ID 'xyz'." to stderr, exits with code 1
- **Test**: Invoke with nonexistent ID, assert error message and exit code

### User declines confirmation
- **Scenario**: User runs `crew delete <id>` and answers "N" at the prompt
- **Behavior**: Prints "Cancelled.", task remains in `tasks.json`
- **Test**: Invoke with input "N", assert task still exists

### Delete last task (empty state transition)
- **Scenario**: Only one task exists, user deletes it via TUI
- **Behavior**: Task removed, `#task-list` hidden, `#empty-state` shown
- **Test**: Manual smoke test in TUI

### No task highlighted in TUI
- **Scenario**: User presses `d` when no task is highlighted (empty list or splash visible)
- **Behavior**: Nothing happens — `action_delete_task` returns early
- **Test**: Implicit — no crash when `highlighted_child` is not a `TaskItem`

### Save failure during delete
- **Scenario**: Disk error when writing updated `tasks.json`
- **Behavior**: TUI shows "Failed to delete task" notification, list unchanged. CLI lets exception propagate.
- **Test**: Mock `save_tasks` to raise `OSError` in TUI path

### Concurrent modification
- **Scenario**: Task is deleted via CLI while TUI is open
- **Behavior**: TUI still shows the task until refreshed. Last write wins.
- **Test**: Not tested — documented as known limitation for single-user tool

## Acceptance Criteria

### AC-1: CLI delete removes task
- **Given** `tasks.json` contains a task with ID "abc123"
- **When** the user runs `crew delete abc123` and confirms with "y"
- **Then** the task is removed from `tasks.json`

### AC-2: CLI shows title in confirmation
- **Given** a task "Buy milk" with ID "abc123" exists
- **When** the user runs `crew delete abc123`
- **Then** the prompt shows `Delete 'Buy milk'? [y/N]`

### AC-3: CLI confirms deletion
- **Given** the user confirms deletion
- **When** the task is removed
- **Then** stdout shows `Deleted: Buy milk [abc123]`

### AC-4: CLI decline cancels deletion
- **Given** the user runs `crew delete abc123`
- **When** the user answers "N" at the prompt
- **Then** stdout shows "Cancelled." and the task remains in `tasks.json`

### AC-5: CLI error for nonexistent ID
- **Given** no task has ID "xyz"
- **When** the user runs `crew delete xyz`
- **Then** stderr shows "Error: No task with ID 'xyz'." and exit code is 1

### AC-6: CLI --yes flag skips confirmation
- **Given** a task with ID "abc123" exists
- **When** the user runs `crew delete abc123 --yes`
- **Then** the task is deleted without a confirmation prompt

### AC-7: delete_task returns deleted task
- **Given** a task with ID "abc123" exists
- **When** `delete_task("abc123")` is called
- **Then** it returns the deleted task dict

### AC-8: delete_task returns None for missing ID
- **Given** no task has ID "xyz"
- **When** `delete_task("xyz")` is called
- **Then** it returns `None` and `tasks.json` is unchanged

### AC-9: TUI delete on keypress
- **Given** the TUI is showing tasks with one highlighted
- **When** the user presses `d`
- **Then** a confirmation dialog appears showing the task title

### AC-10: TUI confirm deletes and removes widget
- **Given** the confirm dialog is shown
- **When** the user presses `y` or Enter
- **Then** the task is removed from `tasks.json` and the row disappears from the list

### AC-11: TUI cancel preserves task
- **Given** the confirm dialog is shown
- **When** the user presses `n` or Escape
- **Then** the dialog closes and the task remains

### AC-12: TUI empty state after last delete
- **Given** only one task exists
- **When** the user deletes it via TUI
- **Then** `#task-list` hides and `#empty-state` shows

### AC-13: TUI no-op when nothing highlighted
- **Given** no task is highlighted (empty list)
- **When** the user presses `d`
- **Then** nothing happens

### AC-14: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on new non-TUI code is above 80%

## Technical Notes

- **Affected files**: `src/crew/config.py` (add `delete_task`), `src/crew/cli.py` (add `delete` command), `src/crew/tui.py` (add `ConfirmDeleteScreen`, update `CrewApp` bindings)
- **New test file**: `tests/test_delete_task.py` — covers `delete_task()`, CLI integration with confirmation
- **Patterns to follow**: Lazy imports in CLI commands, `ModalScreen` with typed dismiss for TUI modals, `click.confirm()` for CLI confirmation
- **Testing CLI confirmation**: Use `CliRunner.invoke(main, ["delete", id], input="y\n")` to simulate user input
- **No model changes**: `Task` TypedDict and `create_task()` are unchanged

## Dependencies

- `src/crew/config.py` — `load_tasks()`, `save_tasks()` (exist)
- `src/crew/tui.py` — `TaskItem`, `ListView` (exist from task-list-view)
- Textual `ModalScreen` (already imported from add-task feature)

## Open Questions

- **Delete by title prefix**: Should users be able to delete by partial title match as a convenience? Deferred — ID-only for now.
