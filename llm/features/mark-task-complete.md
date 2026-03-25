# Feature: Mark Task Complete (Toggle Status)

**Status:** IMPLEMENTED
**Date:** 2026-03-24
**Author:** Feature Architect (AI-assisted)

## Problem

Users can create tasks but cannot mark them as done. Tasks stay in "todo" status forever with no way to change their status from within the application. The `status` field, glyph rendering (`✓` / `○`), and color differentiation already exist in the model and UI — but no mutation path connects them. Without this feature, crew cannot track progress.

## Goals

- Users can toggle task status between "todo" and "done" via CLI (`crew done`) using `--id` or `--title` filters
- Users can toggle the highlighted task's status in the TUI by pressing `x`, with a confirmation modal
- Toggle is bidirectional: todo → done AND done → todo
- CLI confirms each matching task individually before toggling
- `tasks.json` is updated immediately on confirmation
- TUI reflects the new status glyph and color in place without reloading
- Unit test coverage on new code above 80%

## Non-Goals

- Additional statuses beyond "todo" and "done" (e.g., "in-progress", "blocked")
- Bulk toggle without confirmation
- Timestamps for when a task was completed (`completed_at` field)
- Filtering the task list view by status (separate feature)
- Keyboard shortcut to mark all tasks done
- Re-sorting the task list after toggle (future enhancement)

## User Stories

- As a developer, I want to press `x` on a task in the TUI to toggle it between todo and done, so I can track my progress without leaving the interface.
- As a developer, I want to run `crew done --id abc12345` to mark a specific task as done from the command line.
- As a developer, I want to run `crew done --title "bug"` to toggle matching tasks, confirming each one individually.
- As a developer, I want to toggle a "done" task back to "todo" if I marked it by mistake or the work needs to be revisited.

## Design Approach

### Data Layer (`src/crew/config.py`)

Add one function:

- `toggle_task_status(task_id: str) -> dict[str, Any] | None` — loads tasks, finds the task by ID, flips its `status` between "todo" and "done", saves, and returns the updated task dict. Returns `None` if the ID is not found.

Reuses the existing `find_tasks()` function (from the delete-task feature) for CLI filtering.

### CLI Command (`src/crew/cli.py`)

Add a `crew done` command with options:
- `--id` — exact task ID
- `--title` — substring match (case-insensitive)

At least one filter is required. Matching tasks are presented one by one showing the direction of the toggle (`todo → done` or `done → todo`). On confirmation via `click.confirm()`, `toggle_task_status(id)` is called. Final summary: "Toggled N task(s)."

### TUI (`src/crew/tui.py`)

`ConfirmToggleScreen(ModalScreen[bool])` — a confirmation modal:
- Shows the task title and the toggle direction (e.g., "Mark 'Fix bug' as done?")
- `y` key dismisses with `True`, `n` or Escape dismisses with `False`

`CrewApp` gets an `x` keybinding:
1. Check if a task is highlighted; if not, show notification "No task selected"
2. Determine the new status (flip todo/done)
3. Push `ConfirmToggleScreen` with the task title and new status
4. On confirmation: call `toggle_task_status(id)`, update the `TaskItem` widget's data and re-render the label with new glyph/color
5. On `OSError`: show notification "Failed to update task"

### Data Flow

```
CLI path:
  crew done --title "bug"
    → find_tasks(title="bug") → list of matches
    → for each match:
        old_status = task["status"]
        new_status = "done" if old == "todo" else "todo"
        click.confirm("Mark 'title' [id] todo → done?")
        → if yes: toggle_task_status(id) → load + flip + save
    → echo "Toggled N task(s)."
    (no filters: echo error, exit 1)
    (no matches: echo "No matching tasks found.")

TUI path:
  press 'x'
    → action_toggle_status()
    → check highlighted_child exists
    → compute new_status
    → push ConfirmToggleScreen(title, old_status, new_status)
    → user presses 'y'
    → _on_toggle_confirmed(True, item):
        → toggle_task_status(id) → load + flip + save
        → update item.task_data with returned dict
        → re-render Label with new glyph and color
    → user presses 'n' or Escape:
        → _on_toggle_confirmed(False, item) → no-op
```

## Sample Implementation

```python
# === config.py — toggle helper ===
def toggle_task_status(task_id: str) -> dict[str, Any] | None:
    """Toggle a task's status between 'todo' and 'done'.

    Returns the updated task dict, or None if the ID was not found.
    """
    tasks = load_tasks()
    for task in tasks:
        if task.get("id") == task_id:
            task["status"] = "done" if task.get("status") == "todo" else "todo"
            save_tasks(tasks)
            return task
    return None


# === cli.py — done command with per-task confirmation ===
@main.command()
@click.option("--id", "task_id", default=None, help="Task ID (exact match)")
@click.option("--title", default=None, help="Title (substring match)")
def done(task_id, title):
    """Toggle task status between todo and done."""
    from crew.config import find_tasks, toggle_task_status

    if not any([task_id, title]):
        click.echo("Error: Provide --id or --title.", err=True)
        raise SystemExit(1)
    matches = find_tasks(id=task_id, title=title)
    if not matches:
        click.echo("No matching tasks found.")
        return
    toggled = 0
    for task in matches:
        old = task["status"]
        new = "done" if old == "todo" else "todo"
        if click.confirm(f"Mark '{task['title']}' [{task['id']}] {old} → {new}?"):
            toggle_task_status(task["id"])
            toggled += 1
    click.echo(f"Toggled {toggled} task(s).")


# === tui.py — confirmation modal ===
class ConfirmToggleScreen(ModalScreen[bool]):
    """Confirmation modal before toggling task status."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, task_title: str, old_status: str, new_status: str) -> None:
        super().__init__()
        self.task_title = task_title
        self.old_status = old_status
        self.new_status = new_status

    def compose(self) -> ComposeResult:
        yield Static(
            f"Mark '{self.task_title}' as {self.new_status}?", id="confirm-prompt"
        )
        yield Static("[y] Yes  [n/Esc] No", id="confirm-hint")

    def key_y(self) -> None:
        self.dismiss(True)

    def key_n(self) -> None:
        self.dismiss(False)

    def action_cancel(self) -> None:
        self.dismiss(False)


# === CrewApp additions ===
# Add to BINDINGS: ("x", "toggle_status", "Toggle Done")

def action_toggle_status(self) -> None:
    task_list = self.query_one("#task-list", ListView)
    if task_list.highlighted_child is None:
        self.notify("No task selected", severity="warning")
        return
    item = task_list.highlighted_child
    old = item.task_data.get("status", "todo")
    new = "done" if old == "todo" else "todo"
    self.push_screen(
        ConfirmToggleScreen(item.task_data.get("title", ""), old, new),
        callback=lambda confirmed: self._on_toggle_confirmed(confirmed, item),
    )

def _on_toggle_confirmed(self, confirmed: bool, item: TaskItem) -> None:
    if not confirmed:
        return
    from crew.config import toggle_task_status
    try:
        updated = toggle_task_status(item.task_data["id"])
    except OSError:
        self.notify("Failed to update task", severity="error")
        return
    if updated is None:
        self.notify("Task not found", severity="error")
        return
    item.task_data = updated
    glyph = status_glyph(updated)
    glyph_color = "#888888" if updated.get("status") == "done" else "#e8a838"
    badge = ""
    if p := updated.get("priority"):
        color = TaskItem.PRIORITY_COLORS.get(p, "dim")
        badge = f" [{color}][{p}][/]"
    title = updated.get("title", "")
    item.query_one(Label).update(f"  [{glyph_color}]{glyph}[/]  {title}{badge}")
```

## Edge Cases & Error Handling

### Toggle non-existent ID
- **Scenario**: `toggle_task_status("nonexistent")` called with an ID not in `tasks.json`
- **Behavior**: Returns `None`, no file modification
- **Test**: Unit test asserting `None` return and unchanged file

### CLI with no filters
- **Scenario**: User runs `crew done` with no options
- **Behavior**: Prints error "Provide --id or --title." to stderr, exits with code 1
- **Test**: CLI integration test asserting error output and exit code

### No matching tasks (CLI)
- **Scenario**: Filters match zero tasks
- **Behavior**: Prints "No matching tasks found." and exits normally
- **Test**: CLI integration test with non-matching filter

### User declines all confirmations (CLI)
- **Scenario**: Multiple matches, user says "no" to every prompt
- **Behavior**: No tasks toggled, prints "Toggled 0 task(s)."
- **Test**: CLI test with mocked input

### No task highlighted (TUI)
- **Scenario**: User presses `x` when no task is highlighted
- **Behavior**: Notification "No task selected"
- **Test**: Unit test on `action_toggle_status` with no highlighted child

### Confirmation declined (TUI)
- **Scenario**: User presses `n` or Escape in `ConfirmToggleScreen`
- **Behavior**: Modal closes, task status unchanged, no file modification
- **Test**: Unit test on `ConfirmToggleScreen` dismiss with `False`

### Save failure on toggle
- **Scenario**: `save_tasks()` raises `OSError` during toggle
- **Behavior**: TUI shows notification "Failed to update task", task status unchanged in UI. CLI lets exception propagate.
- **Test**: Unit test with mocked `save_tasks` raising `OSError`

### Task not found after confirmation (TUI)
- **Scenario**: Task deleted between modal open and confirmation (race condition)
- **Behavior**: `toggle_task_status` returns `None`, TUI shows notification "Task not found"
- **Test**: Unit test with mocked `toggle_task_status` returning `None`

### Toggle already-done task back to todo
- **Scenario**: User presses `x` on a task with status "done"
- **Behavior**: Confirmation shows "Mark 'title' as todo?", status flips to "todo", glyph changes from ✓ to ○
- **Test**: Unit test asserting bidirectional toggle

### Title substring matches multiple tasks (CLI)
- **Scenario**: `crew done --title "bug"` matches 3 tasks
- **Behavior**: Each task presented for confirmation individually with its current toggle direction
- **Test**: CLI test with multiple matches and mixed confirmations

### Task with missing status field
- **Scenario**: A task dict has no `status` key (corrupt or legacy data)
- **Behavior**: `toggle_task_status` treats missing status as not "todo" (via `task.get("status") == "todo"` being falsy) → sets to "todo". `status_glyph` already handles this with the else branch returning "○".
- **Test**: Unit test with task missing status field

## Acceptance Criteria

### AC-1: toggle_task_status flips todo to done
- **Given** a task with ID "abc12345" and status "todo" exists in `tasks.json`
- **When** `toggle_task_status("abc12345")` is called
- **Then** the task's status is "done" in `tasks.json` and the updated task dict is returned

### AC-2: toggle_task_status flips done to todo
- **Given** a task with ID "abc12345" and status "done" exists in `tasks.json`
- **When** `toggle_task_status("abc12345")` is called
- **Then** the task's status is "todo" in `tasks.json` and the updated task dict is returned

### AC-3: toggle_task_status returns None for missing ID
- **Given** no task with ID "nonexistent" exists
- **When** `toggle_task_status("nonexistent")` is called
- **Then** `tasks.json` is unchanged and the function returns `None`

### AC-4: CLI requires at least one filter
- **Given** no options are provided
- **When** the user runs `crew done`
- **Then** stderr shows an error and exit code is 1

### AC-5: CLI shows "no matches" message
- **Given** no tasks match the filter
- **When** the user runs `crew done --title "nonexistent"`
- **Then** stdout shows "No matching tasks found."

### AC-6: CLI confirms each match individually
- **Given** 3 tasks match `--title "bug"`
- **When** the user runs `crew done --title "bug"`
- **Then** the user is prompted for each task showing the toggle direction, and only confirmed tasks are toggled

### AC-7: CLI summary after toggling
- **Given** the user confirms 2 of 3 matches
- **When** all prompts are answered
- **Then** stdout shows "Toggled 2 task(s)."

### AC-8: TUI toggle keybinding opens confirmation
- **Given** a task is highlighted in the TUI
- **When** the user presses `x`
- **Then** a confirmation modal appears showing the task title and new status

### AC-9: TUI confirm toggles status and updates display
- **Given** the `ConfirmToggleScreen` is showing for a "todo" task
- **When** the user presses `y`
- **Then** the task's status is "done" in `tasks.json`, the glyph changes to ✓, and the glyph color changes to gray

### AC-10: TUI confirm toggles done back to todo
- **Given** the `ConfirmToggleScreen` is showing for a "done" task
- **When** the user presses `y`
- **Then** the task's status is "todo" in `tasks.json`, the glyph changes to ○, and the glyph color changes to gold

### AC-11: TUI cancel preserves status
- **Given** the `ConfirmToggleScreen` is showing
- **When** the user presses `n` or Escape
- **Then** the modal closes and the task status is unchanged

### AC-12: TUI no selection notification
- **Given** no task is highlighted
- **When** the user presses `x`
- **Then** a notification "No task selected" is shown

### AC-13: TUI save failure handling
- **Given** the user confirms toggling
- **When** `toggle_task_status()` raises an `OSError`
- **Then** the task status is unchanged in the UI and a notification "Failed to update task" is shown

### AC-14: TUI task-not-found handling
- **Given** the user confirms toggling
- **When** `toggle_task_status()` returns `None`
- **Then** a notification "Task not found" is shown

### AC-15: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on new code is above 80%

## Technical Notes

- **Affected files**: `src/crew/config.py` (add `toggle_task_status`), `src/crew/cli.py` (add `done` command), `src/crew/tui.py` (add `ConfirmToggleScreen`, update `CrewApp` bindings and callbacks)
- **New test file**: `tests/test_mark_task_complete.py` — covers `toggle_task_status()`, CLI integration, TUI confirmation flow
- **Patterns to follow**: Lazy imports in CLI commands, `ModalScreen` with typed dismiss, read-modify-write persistence, `OSError` guarding in TUI callbacks
- **No data model changes**: `Task` TypedDict already has `status: str`; `status_glyph()` already handles both values
- **Depends on delete-task**: Reuses `find_tasks()` from `config.py` (introduced by delete-task feature). If delete-task is not yet implemented, `find_tasks()` must be added as part of this feature.
- **Label re-rendering**: The TUI callback reconstructs the full label string (glyph + title + badge) to update the `TaskItem` in place. This duplicates `TaskItem.compose()` logic — acceptable for now, could be refactored into a shared method later.

## Dependencies

- `src/crew/config.py` — `load_tasks()`, `save_tasks()`, `find_tasks()` (exists or introduced by delete-task)
- `src/crew/models.py` — `Task` TypedDict, `status_glyph()` (exist)
- `src/crew/tui.py` — `TaskItem`, `ListView` (exist from task-list-view feature)
- Textual `ModalScreen` (available, already used by `AddTaskScreen`)
- Click `confirm()` (available in click >=8.1)

## Smoke Test Checklist

1. `uv run crew done` (no options) → error message, exit 1
2. `uv run crew done --title "nonexistent"` → "No matching tasks found."
3. `uv run crew done --id <valid-id>` → confirmation prompt showing toggle direction, then "Toggled 1 task(s)."
4. `uv run crew done --title "bug"` → prompts for each matching task
5. `cat $XDG_DATA_HOME/crew/tasks.json` → status field updated
6. Run `crew done --id <same-id>` again → toggles back, status is "todo" again
7. In TUI, highlight a todo task, press `x` → confirmation "Mark 'title' as done?"
8. Press `y` → glyph changes to ✓ (gray)
9. Press `x` on the same task again → confirmation "Mark 'title' as todo?"
10. Press `y` → glyph changes back to ○ (gold)
11. Press `x`, then press `n` → status unchanged
12. Press `x`, then press Escape → status unchanged
13. Press `x` with no tasks → "No task selected" notification

## Open Questions

- **Label re-rendering duplication**: The TUI callback reconstructs the label string outside of `TaskItem.compose()`. A future refactor could extract a `render_label()` method on `TaskItem` to share this logic.
- **find_tasks dependency**: If delete-task is not implemented first, `find_tasks()` must be added as part of this feature.