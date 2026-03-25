# Feature: Edit Task

**Status:** IMPLEMENTED
**Date:** 2026-03-24
**Author:** Feature Architect (AI-assisted)

## Problem

Users can create tasks with metadata via `crew add`, but once a task exists there is no way to modify its fields. If a user needs to change a title, update priority, add notes, set a due date, or fix tags, they must hand-edit `tasks.json`. The TUI add-task modal is title-only by design, so metadata can only be set at creation time via CLI flags. Without an edit capability, task management is rigid and error-prone.

## Goals

- Users can edit any task field via CLI (`crew edit <ID>` with field flags)
- Users can edit tasks via TUI by pressing `e` to open a multi-field modal pre-filled with current values
- Only specified fields are updated; unspecified fields remain unchanged
- Changes persist to `tasks.json` immediately
- TUI task list updates in place after editing (glyph, title, priority badge)
- Test coverage on new non-TUI code above 80%

## Non-Goals

- Editing multiple tasks at once (batch edit)
- Undo/revert edits
- Edit history or audit trail
- Field-level validation beyond empty title check (e.g., date format validation)
- Inline editing in the task list (always opens a modal)

## User Stories

- As a developer, I want to run `crew edit <ID> --priority high` to change a task's priority without re-creating it.
- As a developer, I want to press `e` in the TUI to open an edit modal with all fields pre-filled, so I can update any detail without leaving the interface.
- As a developer, I want to clear a field (e.g., remove priority) by passing a sentinel value like `--priority none`.

## Design Approach

### Update Helper (`src/crew/config.py`)

Add `update_task(task_id: str, **fields: Any) -> dict[str, Any] | None`:
- Validates that all keys in `fields` are valid `Task` TypedDict keys; raises `ValueError` for unknown keys
- Loads tasks, finds the one matching `task_id`
- Overwrites only the provided keys (leaves others untouched)
- Saves and returns the updated task dict, or `None` if ID not found

### CLI Command (`src/crew/cli.py`)

Add a `crew edit` command:
```
crew edit a1b2c3d4 --title "New title" --priority high --due-date 2026-04-01
crew edit a1b2c3d4 --priority none    # clears priority
crew edit a1b2c3d4 --tags "ops,release" --notes "Updated notes"
crew edit a1b2c3d4 --status done
```
- `ID`: required positional argument
- `--title`: new title (validated non-empty after strip)
- `--priority / -p`: `high`, `medium`, `low`, or `none` (clears)
- `--notes / -n`: new notes string
- `--due-date / -d`: new due date string, or `none` (clears)
- `--tags / -t`: comma-separated tags (replaces existing tags entirely)
- `--add-tag`: add a single tag to existing tags
- `--remove-tag`: remove a single tag from existing tags
- `--status / -s`: `todo` or `done`

If `--tags` is provided alongside `--add-tag` or `--remove-tag`, `--tags` wins and the others are ignored.

If no flags provided, prints "No changes specified." and returns. If ID not found, prints error and exits 1. Empty title rejected with error.

### TUI Modal (`src/crew/tui.py`)

`EditTaskScreen(ModalScreen[dict | None])` — multi-field edit modal:
- Pre-fills all fields with current task values
- Input widgets for: title, priority, notes, due date, tags
- Save button (or Enter on last field) submits
- Escape cancels (dismisses with `None`)
- Empty title shows notification and stays open
- Dismisses with a dict of updated field values on save

`CrewApp` gets an `e` keybinding:
1. Check highlighted `TaskItem` exists
2. Push `EditTaskScreen` with current `task_data`
3. On dismiss with dict: call `update_task(id, **fields)`, update widget in place
4. On dismiss with `None`: no-op
5. On `OSError`: notify "Failed to update task"

### Data Flow

```
CLI path:
  crew edit a1b2c3d4 --priority high --notes "Updated"
    → load_tasks() → find task by ID
    → if not found: error + exit 1
    → build updates dict from flags
    → if empty: "No changes specified."
    → update_task(id, priority="high", notes="Updated")
    → "Updated: Task title [a1b2c3d4]"

TUI path:
  press 'e' on highlighted task
    → push EditTaskScreen(task_data)
    → user edits fields, clicks Save
    → dismiss({"title": ..., "priority": ..., ...})
    → _on_task_edited callback:
        → update_task(id, **fields)
        → update TaskItem.task_data + re-render label
    → user presses Escape:
        → dismiss(None) → no-op
```

## Sample Implementation

```python
# === config.py — update helper with key validation ===
TASK_FIELDS = frozenset(Task.__annotations__)  # valid Task TypedDict keys

def update_task(task_id: str, **fields: Any) -> dict[str, Any] | None:
    """Update fields on a task by ID. Returns updated task or None.

    Raises ValueError if any key is not a valid Task field.
    """
    invalid = set(fields) - TASK_FIELDS
    if invalid:
        raise ValueError(f"Unknown task fields: {', '.join(sorted(invalid))}")
    tasks = load_tasks()
    for task in tasks:
        if task.get("id") == task_id:
            for key, value in fields.items():
                task[key] = value
            save_tasks(tasks)
            return task
    return None


# === cli.py — edit command ===
@main.command()
@click.argument("task_id", metavar="ID")
@click.option("--title", default=None, help="New title.")
@click.option("--priority", "-p",
              type=click.Choice(["high", "medium", "low", "none"]),
              default=None, help="Priority (use 'none' to clear).")
@click.option("--notes", "-n", default=None, help="New notes.")
@click.option("--due-date", "-d", default=None, help="Due date.")
@click.option("--tags", "-t", default=None, help="Comma-separated tags (replaces all).")
@click.option("--add-tag", default=None, help="Add a tag.")
@click.option("--remove-tag", default=None, help="Remove a tag.")
@click.option("--status", "-s",
              type=click.Choice(["todo", "done"]),
              default=None, help="Task status.")
def edit(task_id, title, priority, notes, due_date, tags, add_tag, remove_tag, status):
    """Edit a task's fields by ID."""
    from crew.config import load_tasks, update_task

    tasks = load_tasks()
    target = next((t for t in tasks if t.get("id") == task_id), None)
    if target is None:
        click.echo(f"Error: No task with ID '{task_id}'.", err=True)
        raise SystemExit(1)

    updates = {}
    if title is not None:
        title = title.strip()
        if not title:
            click.echo("Error: Title cannot be empty.", err=True)
            raise SystemExit(1)
        updates["title"] = title
    if priority is not None:
        updates["priority"] = None if priority == "none" else priority
    if notes is not None:
        updates["notes"] = notes
    if due_date is not None:
        updates["due_date"] = None if due_date == "none" else due_date
    if tags is not None:
        # --tags wins over --add-tag / --remove-tag
        updates["tags"] = [
            t.strip() for t in tags.split(",") if t.strip()
        ]
    else:
        current_tags = list(target.get("tags", []))
        modified = False
        if add_tag is not None:
            tag = add_tag.strip()
            if tag and tag not in current_tags:
                current_tags.append(tag)
                modified = True
        if remove_tag is not None:
            tag = remove_tag.strip()
            if tag in current_tags:
                current_tags.remove(tag)
                modified = True
        if modified:
            updates["tags"] = current_tags
    if status is not None:
        updates["status"] = status

    if not updates:
        click.echo("No changes specified.")
        return

    updated = update_task(task_id, **updates)
    click.echo(f"Updated: {updated['title']} [{task_id}]")


# === tui.py — multi-field edit modal ===
from textual.widgets import Button

class EditTaskScreen(ModalScreen[dict | None]):
    """Multi-field edit modal for a task."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, task_data: dict) -> None:
        super().__init__()
        self._original = task_data

    def compose(self) -> ComposeResult:
        yield Static("Edit Task", id="edit-header")
        yield Input(value=self._original.get("title", ""),
                    placeholder="Title", id="edit-title")
        yield Input(value=self._original.get("priority") or "",
                    placeholder="Priority (high/medium/low)",
                    id="edit-priority")
        yield Input(value=self._original.get("notes", ""),
                    placeholder="Notes", id="edit-notes")
        yield Input(value=self._original.get("due_date") or "",
                    placeholder="Due date", id="edit-due-date")
        yield Input(value=",".join(self._original.get("tags", [])),
                    placeholder="Tags (comma-separated)",
                    id="edit-tags")
        yield Button("Save", id="edit-save")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "edit-save":
            self._submit()

    def _submit(self) -> None:
        title = self.query_one("#edit-title", Input).value.strip()
        if not title:
            self.notify("Title cannot be empty", severity="error")
            return
        pri = self.query_one("#edit-priority", Input).value.strip()
        dd = self.query_one("#edit-due-date", Input).value.strip()
        tags_str = self.query_one("#edit-tags", Input).value
        self.dismiss({
            "title": title,
            "priority": pri if pri in ("high", "medium", "low") else None,
            "notes": self.query_one("#edit-notes", Input).value,
            "due_date": dd or None,
            "tags": [t.strip() for t in tags_str.split(",") if t.strip()],
        })

    def action_cancel(self) -> None:
        self.dismiss(None)


# === CrewApp additions ===
# BINDINGS: ("e", "edit_task", "Edit")

def action_edit_task(self) -> None:
    item = self.query_one("#task-list", ListView).highlighted_child
    if not isinstance(item, TaskItem):
        self.notify("No task selected", severity="warning")
        return
    self.push_screen(
        EditTaskScreen(dict(item.task_data)),
        callback=lambda result: self._on_task_edited(result, item),
    )

def _on_task_edited(self, result: dict | None, item: TaskItem) -> None:
    if result is None:
        return
    from crew.config import update_task
    try:
        updated = update_task(item.task_data["id"], **result)
    except OSError:
        self.notify("Failed to update task", severity="error")
        return
    if updated is None:
        self.notify("Task not found", severity="error")
        return
    item.task_data = updated
    # Re-render label
    glyph = status_glyph(updated)
    glyph_color = "#888888" if updated.get("status") == "done" else "#e8a838"
    badge = ""
    if p := updated.get("priority"):
        color = TaskItem.PRIORITY_COLORS.get(p, "dim")
        badge = f" [{color}][{p}][/]"
    item.query_one(Label).update(
        f"  [{glyph_color}]{glyph}[/]  {updated.get('title', '')}{badge}"
    )
```

## Edge Cases & Error Handling

### Task ID not found
- **Scenario**: `crew edit xyz --title "New"`
- **Behavior**: Prints "Error: No task with ID 'xyz'." to stderr, exits 1
- **Test**: CLI test with nonexistent ID

### No flags provided
- **Scenario**: `crew edit a1b2c3d4` with no field flags
- **Behavior**: Prints "No changes specified." and exits normally
- **Test**: CLI test with no options

### Empty title
- **Scenario**: `crew edit a1b2c3d4 --title ""`
- **Behavior**: Prints "Error: Title cannot be empty." to stderr, exits 1
- **Test**: CLI test with empty title

### Clear priority with "none"
- **Scenario**: `crew edit a1b2c3d4 --priority none`
- **Behavior**: Sets `priority` to `None` in the task
- **Test**: CLI test asserting `priority` is `None` after edit

### Clear due date with "none"
- **Scenario**: `crew edit a1b2c3d4 --due-date none`
- **Behavior**: Sets `due_date` to `None` in the task
- **Test**: CLI test asserting `due_date` is `None` after edit

### Tags replacement
- **Scenario**: Task has tags `["old"]`, user runs `--tags "new,updated"`
- **Behavior**: Tags replaced entirely with `["new", "updated"]`
- **Test**: CLI test asserting old tags are gone

### Partial update preserves other fields
- **Scenario**: `crew edit a1b2c3d4 --priority high` on a task with notes and tags
- **Behavior**: Only `priority` changes; `notes`, `tags`, `title` etc. are preserved
- **Test**: CLI test asserting untouched fields unchanged

### TUI cancel preserves task
- **Scenario**: User presses Escape in EditTaskScreen
- **Behavior**: Modal closes, no changes saved
- **Test**: TUI smoke test

### TUI empty title rejected
- **Scenario**: User clears the title field and clicks Save
- **Behavior**: Notification "Title cannot be empty", modal stays open
- **Test**: TUI smoke test

### Invalid priority in TUI
- **Scenario**: User types "critical" in priority field
- **Behavior**: Treated as invalid, priority set to `None`
- **Test**: TUI smoke test

### Save failure
- **Scenario**: `save_tasks()` raises `OSError`
- **Behavior**: TUI shows "Failed to update task" notification. CLI lets exception propagate.
- **Test**: Mock test for TUI path

## Acceptance Criteria

### AC-1: CLI edit updates specified fields
- **Given** a task with ID "abc123" exists with priority `None`
- **When** the user runs `crew edit abc123 --priority high`
- **Then** the task's priority is "high" in `tasks.json` and stdout confirms the update

### AC-2: CLI edit preserves unspecified fields
- **Given** a task with notes "Important" and tags `["work"]`
- **When** the user runs `crew edit <ID> --priority low`
- **Then** notes remain "Important" and tags remain `["work"]`

### AC-3: CLI edit with all flags
- **Given** a task exists
- **When** the user runs `crew edit <ID> --title "New" -p high -n "Notes" -d 2026-04-01 -t "a,b" -s done`
- **Then** all fields are updated accordingly

### AC-4: CLI error for nonexistent ID
- **Given** no task has ID "xyz"
- **When** the user runs `crew edit xyz --title "New"`
- **Then** stderr shows error and exit code is 1

### AC-5: CLI no flags prints message
- **Given** a task exists
- **When** the user runs `crew edit <ID>` with no field flags
- **Then** stdout shows "No changes specified."

### AC-6: CLI empty title rejected
- **Given** a task exists
- **When** the user runs `crew edit <ID> --title ""`
- **Then** stderr shows "Error: Title cannot be empty." and exit code is 1

### AC-7: CLI priority "none" clears priority
- **Given** a task with priority "high"
- **When** the user runs `crew edit <ID> --priority none`
- **Then** the task's priority is `None`

### AC-8: CLI due-date "none" clears due date
- **Given** a task with due_date "2026-04-01"
- **When** the user runs `crew edit <ID> --due-date none`
- **Then** the task's due_date is `None`

### AC-9: CLI tags replacement
- **Given** a task with tags `["old"]`
- **When** the user runs `crew edit <ID> --tags "new,updated"`
- **Then** the task's tags are `["new", "updated"]`

### AC-10: CLI status change
- **Given** a task with status "todo"
- **When** the user runs `crew edit <ID> --status done`
- **Then** the task's status is "done"

### AC-11: update_task validates field keys
- **Given** a task exists
- **When** `update_task(id, invalid_field="value")` is called
- **Then** a `ValueError` is raised listing the unknown field

### AC-12: CLI --add-tag appends a tag
- **Given** a task with tags `["work"]`
- **When** the user runs `crew edit <ID> --add-tag "urgent"`
- **Then** the task's tags are `["work", "urgent"]`

### AC-13: CLI --remove-tag removes a tag
- **Given** a task with tags `["work", "urgent"]`
- **When** the user runs `crew edit <ID> --remove-tag "urgent"`
- **Then** the task's tags are `["work"]`

### AC-14: CLI --tags wins over --add-tag/--remove-tag
- **Given** a task with tags `["old"]`
- **When** the user runs `crew edit <ID> --tags "new" --add-tag "extra"`
- **Then** the task's tags are `["new"]` (--add-tag ignored)

### AC-15: update_task returns None for missing ID
- **Given** no task has ID "xyz"
- **When** `update_task("xyz", title="New")` is called
- **Then** it returns `None` and `tasks.json` is unchanged

### AC-16: TUI edit opens modal on keypress
- **Given** a task is highlighted in the TUI
- **When** the user presses `e`
- **Then** a multi-field edit modal opens pre-filled with current values

### AC-17: TUI edit saves changes
- **Given** the EditTaskScreen is open
- **When** the user modifies fields and clicks Save
- **Then** the task is updated in `tasks.json` and the list row reflects changes

### AC-18: TUI edit cancel preserves task
- **Given** the EditTaskScreen is open
- **When** the user presses Escape
- **Then** the modal closes with no changes saved

### AC-19: TUI edit empty title rejected
- **Given** the EditTaskScreen is open
- **When** the user clears the title and clicks Save
- **Then** a notification "Title cannot be empty" appears and the modal stays open

### AC-20: TUI no selection notification
- **Given** no task is highlighted
- **When** the user presses `e`
- **Then** a notification "No task selected" is shown

### AC-21: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on new non-TUI code is above 80%

## Technical Notes

- **Affected files**: `src/crew/config.py` (add `update_task`), `src/crew/cli.py` (add `edit` command), `src/crew/tui.py` (add `EditTaskScreen`, update `CrewApp` bindings)
- **New test file**: `tests/test_edit_task.py` — covers `update_task()`, CLI integration
- **Patterns to follow**: Lazy imports in CLI commands, `ModalScreen` with typed dismiss, `**fields` pattern for partial updates
- **New TUI widget**: `Button` import needed (not currently imported in tui.py)
- **No model changes**: `Task` TypedDict is unchanged
- **Tag parsing**: Same comma-split-strip pattern as `create_task()`

## Dependencies

- `src/crew/config.py` — `load_tasks()`, `save_tasks()` (exist)
- `src/crew/tui.py` — `TaskItem`, `ListView`, `status_glyph` (exist)
- Textual `ModalScreen`, `Input`, `Button` (available in textual >=0.80)

## Open Questions

- **Label re-rendering duplication**: The TUI callback and `_on_toggle_confirmed` both reconstruct label strings. A future refactor could extract a shared `TaskItem.refresh_label()` method.
- **Priority validation in TUI**: Invalid priority input is silently treated as `None`. Could add a Select widget instead of free-text Input in a future iteration.
