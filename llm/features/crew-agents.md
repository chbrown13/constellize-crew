# Feature: Crew Agents

**Status:** IMPLEMENTED
**Date:** 2026-03-25
**Author:** Feature Architect (AI-assisted)

## Problem

crew's project vision promises five AI-powered agents (research, memo, breakdown, prioritize, report), but none exist. The `agent_output` field on tasks is always `None`, the Anthropic SDK dependency is unused, and there is no way to invoke AI from CLI or TUI. Without agents, crew is a plain task manager — the "crew" in the name is a lie.

## Goals

- All five agents (research, memo, breakdown, prioritize, report) operational with real Anthropic API calls
- CLI command `crew agent <name> <ID>` runs an agent on a task and prints the result
- TUI keybinding opens an agent picker modal, runs the selected agent with streaming output on the highlighted task
- Agent output persisted to `agent_output` field on the task
- Clear error when `ANTHROPIC_API_KEY` is not set
- Test coverage on new code above 80% using mocked API responses

## Non-Goals

- Conversation history or multi-turn agent interactions
- Agent chaining (running one agent's output into another)
- Custom system prompts or user-configurable agent behavior
- Storing multiple agent outputs per task (last write wins)
- API key in config.toml — environment variable only
- Token usage tracking or cost estimation
- Offline/fallback mode when API is unavailable

## User Stories

- As a developer, I want to run `crew agent breakdown <ID>` so I can get AI-generated subtasks for a complex task without leaving my terminal.
- As a developer, I want to press a key in the TUI, pick an agent from a list, and watch streaming output appear so I can use AI without switching contexts.
- As a developer, I want agent output saved to my task so I can reference it later without re-running the agent.
- As a developer, I want a clear error message when my API key is missing so I know how to fix it.

## Design Approach

### Agent Module (`src/crew/agents.py`)

New module containing all agent logic. Key components:

**`AGENTS` dict** — Maps agent names to system prompts. Each prompt is a focused instruction for Claude:
- `research`: Gather context, background information, and relevant details for a task
- `memo`: Summarize findings or task context into a concise, actionable note
- `breakdown`: Decompose a large task into specific, actionable subtasks
- `prioritize`: Analyze a task's urgency and impact, suggest priority and ordering rationale
- `report`: Generate a status summary covering what's done, what's pending, and blockers

**Module-level constants** — `MODEL = "claude-sonnet-4-6"` and `MAX_TOKENS = 1024`. Single place to change model or token limit.

**`get_client()`** — Creates an `Anthropic()` client. The SDK reads `ANTHROPIC_API_KEY` from the environment automatically. If missing, raises `anthropic.AuthenticationError`.

**`build_prompt(agent_name, task)`** — Constructs `(system_prompt, user_message)` from agent name and task data. The user message includes title, notes, priority, due date, and tags — whatever is present.

**`task_has_context(task)`** — Returns `True` if the task has at least one field beyond title (notes, priority, due_date, or tags). Used by CLI and TUI to warn the user before running an agent on a sparse task.

**`run_agent(agent_name, task)`** — Synchronous call using `client.messages.create()`. Returns the full response text. Used by CLI.

**`stream_agent(agent_name, task)`** — Generator that yields text chunks using `client.messages.stream()`. Used by TUI for real-time display. Two separate functions (not stream wrapping sync) — duplication accepted for clarity.

### CLI Command (`src/crew/cli.py`)

Add `crew agent <name> <ID>`:
- `name`: required, choice of the five agent names
- `ID`: required, task ID
- Looks up task, checks context: if task has only a title (no notes/priority/tags/due_date), warns "This task has minimal context. The agent may produce vague results." and prompts to continue (skippable with `--yes`)
- Runs the agent synchronously, prints output, saves to `agent_output`
- On missing API key: prints "Error: ANTHROPIC_API_KEY not set." to stderr, exits 1
- On API error: prints "Error: <message>" to stderr, exits 1

### TUI Agent Interaction (`src/crew/tui.py`)

**`AgentPickerScreen(ModalScreen[str | None])`** — Modal listing the five agents:
- Renders as a `ListView` with agent names and one-line descriptions
- User highlights an agent and presses Enter to select
- Escape cancels, returns `None`

**`AgentOutputScreen(ModalScreen[None])`** — Streaming output display:
- Shows agent name and task title as header
- `RichLog` or `Static` widget for streaming text (plain text, no markdown rendering)
- Agent runs in a `@work` async worker, yielding chunks to the UI
- On completion: persists output to `agent_output`, shows "Done" indicator
- Escape during streaming: explicitly closes/aborts the stream, discards partial output, shows "Agent cancelled" notification
- Escape after completion: closes the screen normally

**Minimum-context guard in TUI:** Before pushing `AgentOutputScreen`, if the task has only a title, show a notification "This task has minimal context — results may be vague" but proceed without blocking (informational only).

**CrewApp changes:**
- New keybinding: `g` → `action_run_agent` ("aGent" — `a` is taken by add)
- `action_run_agent()`: validates a task is highlighted, pushes `AgentPickerScreen`
- On agent selection: pushes `AgentOutputScreen` which runs the agent with streaming

### Data Flow

```
CLI path:
  crew agent breakdown a1b2c3d4
    → load_tasks() → find task by ID
    → task_has_context(task)? if no: warn + prompt (skip with --yes)
    → run_agent("breakdown", task)
      → get_client() → Anthropic()
      → build_prompt() → (system, user_msg)
      → client.messages.create(model=MODEL, max_tokens=MAX_TOKENS)
      → return full response text
    → update_task(task_id, agent_output=response)
    → click.echo(response)

TUI path:
  press 'g' on highlighted task
    → push AgentPickerScreen
    → user selects "breakdown"
    → task_has_context(task)? if no: notify "minimal context" (informational)
    → push AgentOutputScreen("breakdown", task)
      → @work: stream_agent("breakdown", task)
        → get_client() → Anthropic()
        → build_prompt() → (system, user_msg)
        → client.messages.stream(model=MODEL, max_tokens=MAX_TOKENS)
        → yield chunks → update RichLog widget
      → on complete: update_task(task_id, agent_output=full_text)
      → on Escape mid-stream: abort stream, discard, notify "Agent cancelled"
    → Escape after completion to close
```

## Sample Implementation

```python
# === src/crew/agents.py ===
from anthropic import Anthropic

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 1024

AGENTS = {
    "research": (
        "You are a research agent. Given a task, gather context, background "
        "information, and relevant details. Be thorough but concise."
    ),
    "memo": (
        "You are a memo agent. Summarize the given task and any context into "
        "a concise, actionable note. Use bullet points."
    ),
    "breakdown": (
        "You are a breakdown agent. Decompose the given task into specific, "
        "actionable subtasks. Number each subtask. Keep them concrete."
    ),
    "prioritize": (
        "You are a prioritization agent. Analyze the given task's urgency "
        "and impact. Suggest a priority level and explain your reasoning."
    ),
    "report": (
        "You are a reporting agent. Generate a brief status summary for the "
        "given task covering what is known, what needs attention, and any blockers."
    ),
}

def get_client() -> Anthropic:
    """Create Anthropic client. Reads ANTHROPIC_API_KEY from env."""
    return Anthropic()

def build_prompt(agent_name: str, task: dict) -> tuple[str, str]:
    """Return (system_prompt, user_message) for an agent invocation."""
    system = AGENTS[agent_name]
    parts = [f"Task: {task['title']}"]
    if task.get("notes"):
        parts.append(f"Notes: {task['notes']}")
    if task.get("priority"):
        parts.append(f"Priority: {task['priority']}")
    if task.get("due_date"):
        parts.append(f"Due: {task['due_date']}")
    if task.get("tags"):
        parts.append(f"Tags: {', '.join(task['tags'])}")
    return system, "\n".join(parts)

def task_has_context(task: dict) -> bool:
    """Return True if task has fields beyond just a title."""
    return bool(
        task.get("notes") or task.get("priority")
        or task.get("due_date") or task.get("tags")
    )

def run_agent(agent_name: str, task: dict) -> str:
    """Run an agent synchronously. Returns full response text."""
    client = get_client()
    system, user_msg = build_prompt(agent_name, task)
    message = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": user_msg}],
    )
    return message.content[0].text

def stream_agent(agent_name: str, task: dict):
    """Run an agent with streaming. Yields text chunks."""
    client = get_client()
    system, user_msg = build_prompt(agent_name, task)
    with client.messages.stream(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": user_msg}],
    ) as stream:
        for text in stream.text_stream:
            yield text

# === cli.py — agent command ===
@main.command()
@click.argument("agent_name", type=click.Choice([
    "research", "memo", "breakdown", "prioritize", "report"
]))
@click.argument("task_id", metavar="ID")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompts.")
def agent(agent_name: str, task_id: str, yes: bool) -> None:
    """Run an AI agent on a task."""
    from crew.agents import run_agent, task_has_context
    from crew.config import load_tasks, update_task
    tasks = load_tasks()
    task = next((t for t in tasks if t.get("id") == task_id), None)
    if task is None:
        click.echo(f"Error: No task with ID '{task_id}'.", err=True)
        raise SystemExit(1)
    if not task_has_context(task) and not yes:
        click.echo("Warning: This task has minimal context. Results may be vague.")
        if not click.confirm("Continue?", default=True):
            click.echo("Cancelled.")
            return
    try:
        result = run_agent(agent_name, task)
    except Exception as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    update_task(task_id, agent_output=result)
    click.echo(result)
```

## Edge Cases & Error Handling

### Missing API key
- **Scenario**: `ANTHROPIC_API_KEY` not set in environment
- **Behavior**: Anthropic SDK raises `AuthenticationError`. CLI catches it and prints "Error: ANTHROPIC_API_KEY not set." TUI shows notification with same message.
- **Test**: Mock `Anthropic()` to raise `AuthenticationError`, assert error message

### Invalid agent name (CLI)
- **Scenario**: `crew agent foo a1b2c3d4`
- **Behavior**: Click rejects with "Invalid value" and shows valid choices
- **Test**: CLI integration test asserting Click's built-in validation

### Task not found
- **Scenario**: `crew agent breakdown nonexistent`
- **Behavior**: "Error: No task with ID 'nonexistent'." to stderr, exit 1
- **Test**: CLI test with non-existent ID

### No task highlighted in TUI
- **Scenario**: User presses `g` with no tasks or no selection
- **Behavior**: Notification "No task selected", agent picker does not open
- **Test**: Unit test — invoke action with empty list

### API rate limit or network error
- **Scenario**: Anthropic API returns 429 or network fails
- **Behavior**: CLI prints error message and exits 1. TUI shows notification and closes output screen.
- **Test**: Mock API to raise `APIError`, assert error handling

### Task with minimal data
- **Scenario**: Task has only a title, no notes/priority/tags
- **Behavior**: `build_prompt()` only includes the title line. Agent still runs with minimal context.
- **Test**: Unit test `build_prompt` with title-only task

### Agent output overwrites previous
- **Scenario**: User runs memo agent, then runs research agent on the same task
- **Behavior**: `agent_output` is overwritten with the latest result. Last write wins.
- **Test**: Run agent twice, assert second output stored

### Very long agent output
- **Scenario**: Agent returns a very long response (near max_tokens)
- **Behavior**: Full output stored in `agent_output`. TUI scrolls in RichLog. CLI prints all.
- **Test**: Not specifically tested — `max_tokens=1024` provides a natural bound

### TUI cancel during streaming
- **Scenario**: User presses Escape while agent is streaming
- **Behavior**: Stream is explicitly aborted/closed, worker is cancelled, partial output is discarded, `agent_output` unchanged, "Agent cancelled" notification shown
- **Test**: Manual smoke test

### Minimal-context task
- **Scenario**: Task has only a title, no notes/priority/tags/due_date
- **Behavior**: CLI warns "This task has minimal context. Results may be vague." and prompts to continue (skippable with `--yes`). TUI shows informational notification but proceeds without blocking.
- **Test**: Unit test `task_has_context()` with sparse and rich tasks. CLI test asserting warning is shown.

## Acceptance Criteria

### AC-1: Agent module exists with five agents
- **Given** the `src/crew/agents.py` module exists
- **When** `AGENTS` dict is inspected
- **Then** it contains exactly five keys: research, memo, breakdown, prioritize, report — each with a non-empty system prompt

### AC-2: CLI agent command runs successfully
- **Given** a task exists and `ANTHROPIC_API_KEY` is set
- **When** the user runs `crew agent breakdown <ID>`
- **Then** the agent output is printed to stdout and saved to the task's `agent_output` field

### AC-3: CLI validates agent name
- **Given** the CLI is available
- **When** the user runs `crew agent invalid-name <ID>`
- **Then** Click rejects with "Invalid value" showing valid choices

### AC-4: CLI handles missing task
- **Given** no task with ID "nonexistent" exists
- **When** the user runs `crew agent research nonexistent`
- **Then** stderr shows "Error: No task with ID 'nonexistent'." and exit code is 1

### AC-5: CLI handles missing API key
- **Given** `ANTHROPIC_API_KEY` is not set
- **When** the user runs `crew agent research <ID>`
- **Then** stderr shows an authentication error message and exit code is 1

### AC-6: TUI agent picker opens on keybinding
- **Given** the TUI is running with tasks visible and one highlighted
- **When** the user presses `g`
- **Then** a modal appears listing all five agents

### AC-7: TUI agent picker cancel
- **Given** the agent picker modal is open
- **When** the user presses Escape
- **Then** the modal closes with no agent invoked

### AC-8: TUI streaming output displays
- **Given** the user selects an agent from the picker
- **When** the agent runs
- **Then** a streaming output screen shows text appearing in real-time

### AC-9: TUI agent output persisted
- **Given** an agent finishes streaming in the TUI
- **When** the output screen is closed
- **Then** the task's `agent_output` field contains the full response text

### AC-10: build_prompt includes all task fields
- **Given** a task with title, notes, priority, due_date, and tags
- **When** `build_prompt()` is called
- **Then** the user message contains all five fields

### AC-11: build_prompt handles minimal task
- **Given** a task with only a title
- **When** `build_prompt()` is called
- **Then** the user message contains only the title line

### AC-12: Agent output overwrites previous
- **Given** a task already has `agent_output` from a previous run
- **When** a new agent is run on the same task
- **Then** `agent_output` is replaced with the new result

### AC-13: Minimum-context guard in CLI
- **Given** a task with only a title and no other fields
- **When** the user runs `crew agent research <ID>`
- **Then** a warning about minimal context is shown and the user is prompted to continue

### AC-14: Minimum-context guard skippable
- **Given** a task with only a title
- **When** the user runs `crew agent research <ID> --yes`
- **Then** the agent runs without prompting

### AC-15: TUI cancel aborts stream
- **Given** an agent is streaming output in the TUI
- **When** the user presses Escape
- **Then** the stream is aborted, partial output is discarded, "Agent cancelled" notification is shown, and `agent_output` is unchanged

### AC-16: Model and max_tokens are constants
- **Given** `src/crew/agents.py` exists
- **When** the module is inspected
- **Then** `MODEL` and `MAX_TOKENS` are module-level constants used by both `run_agent` and `stream_agent`

### AC-17: Tests use mocked API responses
- **Given** the test suite runs
- **When** agent tests execute
- **Then** no real API calls are made — all responses are mocked

### AC-18: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on `agents.py` is above 80%

## Technical Notes

- **New file**: `src/crew/agents.py` — agent definitions, prompt builder, sync runner, streaming runner
- **New test file**: `tests/test_agents.py` — mocked API tests for all five agents, prompt building, error handling
- **Modified files**: `src/crew/cli.py` (add `agent` command), `src/crew/tui.py` (add `AgentPickerScreen`, `AgentOutputScreen`, `g` keybinding)
- **Patterns to follow**: Lazy imports in CLI commands, `ModalScreen` with typed dismiss, `@work` for async TUI operations
- **Model**: `claude-sonnet-4-6` — fast and capable for task-scoped operations
- **Max tokens**: 1024 — sufficient for task-level agent output, keeps costs predictable
- **No data model changes**: `Task` TypedDict and `agent_output` field already exist

## Dependencies

- `anthropic>=0.40` (already in `pyproject.toml`, v0.86.0 installed)
- `src/crew/config.py` — `load_tasks()`, `update_task()` (exist)
- `src/crew/models.py` — `Task` TypedDict with `agent_output` field (exists)
- `ANTHROPIC_API_KEY` environment variable (user-provided)

## Smoke Test Checklist

1. `uv run crew agent breakdown <ID>` with a rich task → prints subtask breakdown, saved to `agent_output`
2. `uv run crew agent research <ID>` with a title-only task → shows minimal context warning, proceed → output printed
3. `uv run crew agent research <ID> --yes` with title-only task → no warning, runs directly
4. `uv run crew agent memo <ID>` → prints memo, saved
5. `uv run crew agent prioritize <ID>` → prints priority analysis, saved
6. `uv run crew agent report <ID>` → prints status report, saved
7. `uv run crew agent fake <ID>` → Click rejects with invalid choice
8. `uv run crew agent research nonexistent` → "Error: No task with ID..."
9. Unset `ANTHROPIC_API_KEY`, run `crew agent research <ID>` → auth error
10. In TUI: highlight task, press `g` → agent picker modal opens
11. Select "breakdown" → streaming output screen shows text appearing in real-time
12. Wait for completion → "Done" indicator, press Escape → screen closes
13. Check `tasks.json` → `agent_output` contains the full response
14. Press `g` again, select agent, press Escape mid-stream → "Agent cancelled" notification, `agent_output` unchanged

## Open Questions

- **System prompt tuning**: The initial system prompts are intentionally simple. They may need iteration after real-world testing to produce better output. Defer prompt refinement to a follow-up.
- **Model configurability**: `MODEL` is a constant in `agents.py`. Could be made configurable via config.toml in a future iteration.
- **Multiple outputs**: Currently last-write-wins on `agent_output`. A future feature could store per-agent output history.
