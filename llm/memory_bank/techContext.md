# Tech Context

## Stack

- **Language**: Python 3.12+
- **TUI framework**: Textual >=0.80
- **CLI framework**: Click >=8.1
- **AI integration**: Anthropic SDK >=0.40
- **Config paths**: xdg-base-dirs >=6.0
- **Build system**: Hatchling
- **Package manager**: uv

## Development Setup

```bash
# Install dependencies (including dev group)
uv sync --group dev

# Run the CLI
uv run crew --help

# Launch the TUI
uv run crew tui

# Run as module
uv run python -m crew
```

## Project Structure

```
src/crew/
├── __init__.py      # Package version (__version__ = "0.1.0")
├── __main__.py      # Module entry point (python -m crew)
├── cli.py           # Click command group: add, delete, done, edit, tui, version
├── config.py        # XDG paths, task persistence (CRUD + find + toggle)
├── models.py        # Task TypedDict, status_glyph(), create_task() factory
└── tui.py           # Textual app: splash, task list, modals (add/delete/edit/toggle)

tests/
├── __init__.py
├── test_add_task.py          # create_task(), add_task(), CLI add
├── test_cli.py               # version and tui command tests
├── test_config.py            # Config/data paths, load/save, load_config
├── test_delete_task.py       # delete_task(), CLI delete with confirmation
├── test_edit_task.py         # update_task(), CLI edit with field flags
├── test_mark_task_complete.py # find_tasks(), toggle_task_status(), CLI done
└── test_models.py            # Task TypedDict and status_glyph

llm/
├── memory_bank/     # 5 core knowledge files
└── features/        # Feature specs (task-list-view, add-task, delete-task,
                     #   mark-task-complete, edit-task)
```

## Dependencies

| Package | Purpose |
|---------|---------|
| textual | Interactive terminal UI framework (widgets, layout, events) |
| click | CLI command parsing and help generation |
| anthropic | Claude API client for AI agent features |
| xdg-base-dirs | XDG Base Directory paths for config and data |

### Dev Dependencies

| Package | Purpose |
|---------|---------|
| pytest | Test runner |
| pytest-cov | Coverage reporting |
| ruff | Linter and formatter (line-length 88, Python 3.12 target) |

## Testing

```bash
# Run tests
uv run pytest

# Run with coverage
uv run pytest --cov

# Lint
uv run ruff check src/ tests/
```

93 tests across 7 test files. Coverage: cli.py 100%, config.py 100%, models.py 100%. TUI at 28% (Textual widgets require async test framework).

## Data Storage

- **Config file**: `$XDG_CONFIG_HOME/crew/config.toml` (TOML, loaded with `tomllib`)
- **Task data**: `$XDG_DATA_HOME/crew/tasks.json` (JSON, list of task dicts)
- Directories created on first write via `ensure_dirs()`
