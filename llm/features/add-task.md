# Feature: Add Task

**Status:** VERIFIED
**Date:** 2026-03-24
**Author:** Feature Architect (AI-assisted)

## Problem

Users have no way to create tasks. The TUI shows an empty state with no path to add anything, and the CLI has no `add` command. The persistence layer (`config.save_tasks()`) exists but nothing calls it. Without this feature, crew is a read-only tool.

## Goals

- Users can add tasks via CLI (`crew add "title"`) with optional flags for priority, notes, due date, and tags
- Users can add tasks via TUI by pressing `a` to open a title-only modal for quick capture
- New tasks persist to `tasks.json` immediately
- TUI task list updates in place only after confirming persistence succeeded
- Test coverage on new code above 80%

## Non-Goals

- Setting priority, notes, due date, or tags from the TUI modal (deferred to edit-task feature)
- Editing existing tasks (separate feature)
- Bulk task creation or import
- Task templates or presets
- Validation of due date format beyond basic string capture
- Duplicate title detection
- Undo/redo

## User Stories

- As a developer, I want to run `crew add "Fix login bug" --priority high` so I can quickly capture a task with details from my terminal.
- As a developer, I want to press `a` in the TUI and type a task title so I can add tasks without leaving the interface.
- As a developer, I want new tasks to appear immediately in the TUI list after adding, so I have confidence the task was saved.

## Design Approach

### Task Factory (`src/crew/models.py`)

Add a `create_task()` function as the single source of truth for new task creation, used by both CLI and TUI. Responsibilities:
- Validates title is non-empty after stripping whitespace, raises `ValueError` if not
- Accepts `tags` as `str | list[str] | None` — if a string, splits on commas and silently strips empty/whitespace-only segments
- Generates auto fields: `id` (uuid4 hex, 8 chars), `status` ("todo"), `created_at` (UTC ISO)
- Defaults: `priority=None`, `notes=""`, `due_date=None`, `tags=[]`, `agent_output=None`

### Persistence Helper (`src/crew/config.py`)

Add an `add_task(task: dict[str, Any]) -> None` function that calls `load_tasks()`, appends the new task, and calls `save_tasks()`. `save_tasks()` already calls `ensure_dirs()` to create the data directory if it doesn't exist.

### CLI Command (`src/crew/cli.py`)

Add a `crew add` command:
```
crew add "Fix login bug" --priority high --notes "Check auth flow" --due-date 2026-04-01 --tags "backend,auth"
```
- `TITLE`: required positional argument
- `--priority / -p`: choice of `high`, `medium`, `low` (default: None)
- `--notes / -n`: string (default: empty)
- `--due-date / -d`: string (default: None)
- `--tags / -t`: comma-separated string (default: None, parsed by `create_task()`)

Catches `ValueError` from `create_task()` and displays a friendly error message instead of a traceback. On success, echoes confirmation with title and ID.

### TUI Modal (`src/crew/tui.py`)

`AddTaskScreen(ModalScreen[str | None])` — a lightweight title-only modal:
- Single `Input` widget for the task title
- Press Enter to submit, Escape to cancel
- Empty/whitespace input shows a notification and keeps the modal open

`CrewApp` gets an `a` keybinding that pushes the modal. On dismiss with a title:
1. Call `create_task(title)` to build the task dict
2. Call `add_task(task)` wrapped in try/except — only update the UI if persistence succeeds
3. On success: append `TaskItem` to `ListView`, hide empty state if visible
4. On failure: show notification "Failed to save task"

### Data Flow

```
CLI path:
  crew add "title" --priority high --tags "backend,auth"
    → create_task(title, priority, tags="backend,auth") → Task dict
    → add_task(task) → load_tasks() + append + save_tasks()
    → echo confirmation
    (on ValueError: echo friendly error, exit)

TUI path:
  press 'a'
    → push AddTaskScreen
    → user types title, presses Enter
    → dismiss(title)
    → _on_task_added callback:
        → create_task(title) → Task dict
        → try: add_task(task)
        → on success: ListView.append(TaskItem(task)), hide #empty-state
        → on failure: notify("Failed to save task")
```

## Sample Implementation

```python
# === models.py — task factory with centralized tag parsing ===
import uuid
from datetime import datetime, timezone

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
        created_at=datetime.now(timezone.utc).isoformat(),
    )


# === config.py — append helper ===
def add_task(task: dict[str, Any]) -> None:
    """Append a task to the data file."""
    tasks = load_tasks()
    tasks.append(task)
    save_tasks(tasks)


# === cli.py — add command with friendly error handling ===
@main.command()
@click.argument("title")
@click.option("--priority", "-p", type=click.Choice(["high", "medium", "low"]), default=None)
@click.option("--notes", "-n", default="")
@click.option("--due-date", "-d", default=None, help="Due date (YYYY-MM-DD)")
@click.option("--tags", "-t", default=None, help="Comma-separated tags")
def add(title: str, priority: str | None, notes: str, due_date: str | None, tags: str | None) -> None:
    """Add a new task."""
    from crew.config import add_task
    from crew.models import create_task

    try:
        task = create_task(title, priority=priority, notes=notes, due_date=due_date, tags=tags)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    add_task(task)
    click.echo(f"Added: {task['title']} [{task['id']}]")


# === tui.py — title-only modal ===
from textual.screen import ModalScreen
from textual.widgets import Input

class AddTaskScreen(ModalScreen[str | None]):
    """Lightweight modal for quick task capture (title only)."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    def compose(self) -> ComposeResult:
        yield Static("Add Task", id="add-title")
        yield Input(placeholder="Task title (required)", id="input-title")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        title = event.value.strip()
        if not title:
            self.notify("Title cannot be empty", severity="error")
            return
        self.dismiss(title)

    def action_cancel(self) -> None:
        self.dismiss(None)


# === CrewApp additions ===
# Add to BINDINGS: ("a", "add_task", "Add Task")

def action_add_task(self) -> None:
    self.push_screen(AddTaskScreen(), callback=self._on_task_added)

def _on_task_added(self, title: str | None) -> None:
    if title is None:
        return
    from crew.config import add_task
    from crew.models import create_task

    task = create_task(title)
    try:
        add_task(task)
    except OSError:
        self.notify("Failed to save task", severity="error")
        return
    self.query_one("#task-list", ListView).append(TaskItem(task))
    self.query_one("#task-list").display = True
    self.query_one("#empty-state").display = False
```

## Edge Cases & Error Handling

### Empty or whitespace title
- **Scenario**: `create_task("")` or `create_task("   ")` called from any path
- **Behavior**: Raises `ValueError("Task title cannot be empty.")`. CLI shows friendly error. TUI modal shows notification and stays open.
- **Test**: Unit test `create_task` with empty and whitespace strings, assert `ValueError`

### CLI empty title
- **Scenario**: User runs `crew add ""`
- **Behavior**: CLI catches `ValueError`, prints "Error: Task title cannot be empty." to stderr, exits with code 1
- **Test**: CLI integration test asserting error output and non-zero exit

### TUI empty title submission
- **Scenario**: User presses Enter without typing a title
- **Behavior**: Notification "Title cannot be empty", modal stays open
- **Test**: Unit test on `AddTaskScreen` — submit with empty input, assert no dismiss

### Escape from modal
- **Scenario**: User presses Escape in the add-task modal
- **Behavior**: Modal dismisses with `None`, no task created, list unchanged
- **Test**: Unit test modal cancel path

### First task added (empty state transition)
- **Scenario**: No tasks exist, user adds the first task via TUI
- **Behavior**: `#empty-state` hides, `#task-list` shows with the new task
- **Test**: Manual smoke test — start with no `tasks.json`, add a task, confirm list appears

### Data directory does not exist
- **Scenario**: Fresh install, `$XDG_DATA_HOME/crew/` never created
- **Behavior**: `add_task()` → `save_tasks()` → `ensure_dirs()` creates the directory and writes the file
- **Test**: Unit test using `tmp_path` — call `add_task()` with no pre-existing directory, assert directory and file created

### Save failure
- **Scenario**: Disk full, permissions error, or other OS-level write failure
- **Behavior**: TUI callback catches `OSError`, shows notification "Failed to save task", list unchanged. CLI lets the exception propagate (acceptable for a dev tool).
- **Test**: Unit test — mock `save_tasks` to raise `OSError`, assert notification shown and list unchanged

### Tag parsing edge cases
- **Scenario**: Tags string with extra commas, whitespace, or empty segments: `"ops,,release, ,urgent"`
- **Behavior**: `create_task()` silently strips to `["ops", "release", "urgent"]`
- **Test**: Unit test with messy tag strings, assert clean list output

### Concurrent writes
- **Scenario**: User adds tasks rapidly from both CLI and TUI
- **Behavior**: Last write wins (read-modify-write without locking). Acceptable for single-user local tool.
- **Test**: Not tested — documented as known limitation

### Special characters in title
- **Scenario**: Title contains Rich markup characters like `[bold]` or brackets
- **Behavior**: Rich will interpret markup. Textual's `Label` renders Rich text by default.
- **Test**: Defer — not blocking for initial implementation

## Acceptance Criteria

### AC-1: CLI add creates task with title only
- **Given** no tasks exist
- **When** the user runs `crew add "Buy milk"`
- **Then** `tasks.json` contains one task with title "Buy milk", status "todo", a valid id, and a created_at timestamp

### AC-2: CLI add with all options
- **Given** the CLI is available
- **When** the user runs `crew add "Deploy v2" -p high -n "Needs QA" -d "2026-04-01" -t "ops,release"`
- **Then** the task is saved with priority "high", notes "Needs QA", due_date "2026-04-01", and tags ["ops", "release"]

### AC-3: CLI confirms creation
- **Given** the user runs `crew add "Buy milk"`
- **When** the command completes
- **Then** stdout shows the task title and ID

### AC-4: Empty title rejected at factory level
- **Given** any caller passes an empty or whitespace-only title
- **When** `create_task()` is called
- **Then** a `ValueError` is raised with message "Task title cannot be empty."

### AC-5: CLI shows friendly error for empty title
- **Given** the user runs `crew add ""`
- **When** the command processes the input
- **Then** stderr shows "Error: Task title cannot be empty." and exit code is 1

### AC-6: Tag parsing handles messy input
- **Given** tags input is `"ops,,release, ,urgent"`
- **When** `create_task()` processes it
- **Then** tags field is `["ops", "release", "urgent"]`

### AC-7: TUI modal opens on keypress
- **Given** the TUI is running and showing the task list or empty state
- **When** the user presses `a`
- **Then** a title-only input modal appears

### AC-8: TUI modal creates task
- **Given** the AddTaskScreen is open
- **When** the user types "Fix bug" and presses Enter
- **Then** the modal closes, the task appears in the list, and it is persisted in `tasks.json`

### AC-9: TUI modal cancel
- **Given** the AddTaskScreen is open
- **When** the user presses Escape
- **Then** the modal closes with no task created

### AC-10: TUI empty state transition
- **Given** no tasks exist and the empty state is shown
- **When** the user adds a task via the TUI modal
- **Then** the empty state hides and the task list shows with the new task

### AC-11: TUI title required validation
- **Given** the AddTaskScreen is open
- **When** the user presses Enter with empty or whitespace input
- **Then** a notification "Title cannot be empty" appears and the modal stays open

### AC-12: TUI save failure handling
- **Given** the TUI modal returns a valid title
- **When** `add_task()` raises an `OSError`
- **Then** the task list is not updated and a notification "Failed to save task" is shown

### AC-13: Data directory created on first save
- **Given** the data directory `$XDG_DATA_HOME/crew/` does not exist
- **When** a task is added via CLI or TUI
- **Then** the directory is created and `tasks.json` is written

### AC-14: Shared factory produces consistent structure
- **Given** a task created via CLI and a task created via TUI
- **When** both are loaded from `tasks.json`
- **Then** both have the same structure: id, title, status, priority, notes, due_date, tags, agent_output, created_at

### AC-15: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on new code is above 80%

## Technical Notes

- **Affected files**: `src/crew/models.py` (add `create_task`), `src/crew/config.py` (add `add_task`), `src/crew/cli.py` (add `add` command), `src/crew/tui.py` (add `AddTaskScreen`, update `CrewApp` bindings)
- **New test files**: `tests/test_add_task.py` — covers `create_task()`, `add_task()`, CLI integration, tag parsing
- **Patterns to follow**: Lazy imports in CLI commands (see `cli.py:25`), `ModalScreen` with typed dismiss for TUI modals, `TypedDict` compatibility
- **No data model changes**: `Task` TypedDict is unchanged; `create_task()` is a factory that produces conforming dicts

## Dependencies

- `src/crew/config.py` — `load_tasks()`, `save_tasks()`, `ensure_dirs()` (all exist)
- `src/crew/models.py` — `Task` TypedDict (exists)
- `src/crew/tui.py` — `TaskItem`, `ListView` (exist from task-list-view feature)
- Textual `ModalScreen`, `Input` (available in textual >=0.80)

## Smoke Test Checklist

1. `uv run crew add "Test task"` → prints "Added: Test task [xxxxxxxx]"
2. `uv run crew add "Priority task" -p high -n "Important" -d "2026-04-01" -t "work,urgent"` → prints confirmation
3. `uv run crew add ""` → prints "Error: Task title cannot be empty." to stderr
4. `cat $XDG_DATA_HOME/crew/tasks.json` → tasks present with correct fields
5. `uv run crew tui` → tasks visible in list with correct glyphs and badges
6. In TUI, press `a` → title-only modal opens
7. Type "TUI task", press Enter → modal closes, task appears in list
8. Press `a` again, then press Escape → modal closes, no task added
9. Press `a`, press Enter without typing → notification shown, modal stays open
10. Exit TUI, check `tasks.json` → "TUI task" is present
11. Delete `$XDG_DATA_HOME/crew/` directory entirely, run `crew add "Fresh task"` → directory and file created

## Open Questions

- **Rich markup in titles**: Titles containing `[brackets]` may be interpreted as Rich markup. Defer escaping to a future feature.
- **Due date validation**: Currently accepts any string. Consider adding YYYY-MM-DD validation in a future iteration.