# System Patterns

## Architecture

Layered single-process application with three main layers:

1. **Presentation** — TUI (`src/crew/tui.py`) and CLI (`src/crew/cli.py`)
2. **Domain** — Task model and factory (`src/crew/models.py`)
3. **Persistence** — Config and data I/O (`src/crew/config.py`)

The CLI serves as the entry point (`crew` command group), dispatching to either the TUI or individual CRUD subcommands. The TUI is a Textual `App` that loads and mutates data through the persistence layer.

## Key Patterns

### TypedDict for Data Models
Tasks are `TypedDict` with `total=False` (`src/crew/models.py`), allowing optional fields while maintaining type hints. Aligns naturally with JSON dict storage — no ORM or serialization layer needed.

### Task Factory
`create_task()` in `models.py` is the single source of truth for new task creation. Validates title, parses comma-separated tag strings, generates UUID and UTC timestamp. Used by both CLI `add` and TUI `AddTaskScreen`.

### Load-Mutate-Save Persistence
All data mutations follow the same pattern in `config.py`:
1. `load_tasks()` reads `tasks.json` → `list[dict]`
2. Mutate the list (append, remove, modify in place)
3. `save_tasks()` writes back with `ensure_dirs()`

Functions: `add_task()`, `delete_task()`, `toggle_task_status()`, `update_task()`, `find_tasks()`

### Field Validation on Update
`update_task()` validates `**fields` keys against `_TASK_FIELDS` (derived from Task TypedDict annotations). Raises `ValueError` for unknown keys.

### XDG Base Directory Compliance
All file paths go through `xdg-base-dirs` helpers (`src/crew/config.py`). Config in `$XDG_CONFIG_HOME/crew/`, data in `$XDG_DATA_HOME/crew/`. Directories lazily created on write.

### Async Workers for TUI I/O
Long-running TUI operations use Textual's `@work` decorator. Task loading and splash timing run as concurrent async workers.

### ModalScreen Pattern for TUI Dialogs
All TUI mutations use `ModalScreen` subclasses with typed dismiss:
- `AddTaskScreen(ModalScreen[str | None])` — title input, dismiss with string or None
- `ConfirmDeleteScreen(ModalScreen[bool])` — y/n confirmation
- `ConfirmToggleScreen(ModalScreen[bool])` — y/n confirmation for status toggle
- `EditTaskScreen(ModalScreen[dict | None])` — multi-field form, dismiss with dict or None

Each modal has a callback on `CrewApp` that handles persistence + UI update. All callbacks guard with `try/except OSError` for save failures.

### Lazy Imports in CLI Commands
Heavy modules (TUI, config, models) are imported inside command bodies, avoiding unnecessary imports when only using `--help` or unrelated commands.

### Click Command Group
The CLI uses Click's `@click.group()` pattern with subcommands:
- `crew add <TITLE>` — create task with optional metadata flags
- `crew delete <ID>` — delete with confirmation (`--yes` to skip)
- `crew done` — toggle status with `--id`/`--title` filters
- `crew edit <ID>` — update any field (`--add-tag`/`--remove-tag` for incremental tag ops)
- `crew tui` — launch interactive app
- `crew version` — print version

## Component Relationships

```
cli.py (Click group)
  ├── add command → models.create_task() + config.add_task()
  ├── delete command → config.load_tasks() + config.delete_task()
  ├── done command → config.find_tasks() + config.toggle_task_status()
  ├── edit command → config.load_tasks() + config.update_task()
  ├── tui command → tui.py (CrewApp)
  │     ├── models.py (Task, status_glyph, create_task)
  │     ├── config.py (load_tasks, add_task, delete_task, toggle_task_status, update_task)
  │     └── Modals: AddTaskScreen, ConfirmDeleteScreen, ConfirmToggleScreen, EditTaskScreen
  └── version command → __init__.__version__

config.py (standalone)
  ├── xdg_base_dirs (path resolution)
  ├── tomllib (config loading)
  └── json (task persistence)
```

## Data Flow

### Task Display (TUI startup)
```
CrewApp.on_mount()
  → @work _load_tasks() → config.load_tasks() → ListView.append(TaskItem)
  → @work _dismiss_splash() → sleep(1.5) → _reveal_main()
```

### Task Mutation (CLI or TUI)
```
Add:    create_task(title, ...) → add_task(task) → load + append + save
Delete: load_tasks() → confirm → delete_task(id) → load + remove + save
Toggle: find_tasks(filters) → confirm → toggle_task_status(id) → load + flip + save
Edit:   load_tasks() → update_task(id, **fields) → load + update + save
```

### TUI Modal Flow
```
Keybinding (a/d/e/x) → push_screen(Modal, callback=handler)
  → User interacts → Modal.dismiss(result)
  → handler(result):
    → if None/False: no-op
    → persist via config function
    → update widget in place (append/remove/re-render label)
    → handle empty state transition if needed
```

## Naming Conventions

- **Files**: snake_case (`config.py`, `test_models.py`)
- **Classes**: PascalCase (`CrewApp`, `TaskItem`, `AddTaskScreen`)
- **Functions**: snake_case (`status_glyph`, `load_tasks`, `create_task`)
- **CSS IDs**: kebab-case (`#task-list`, `#splash-container`, `#edit-title`)
- **Constants**: UPPER_SNAKE_CASE (`APP_NAME`, `SPLASH`, `_TASK_FIELDS`)
- **Ruff rules**: E, F, I, N, W, UP (PEP 8 + isort + naming + upgrade)
