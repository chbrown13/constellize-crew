# Active Context

Last updated: 2026-03-25

## Current Focus

Crew Agents feature implemented — all five AI agents (research, memo, breakdown, prioritize, report) working via CLI and TUI.

## Recent Changes

- Created `src/crew/agents.py` — agent definitions, prompt builder, context guard, sync runner, streaming runner
- Added `crew agent <name> <ID>` CLI command with `--yes` flag and minimal-context warning
- Added `AgentPickerScreen` and `AgentOutputScreen` to TUI with `g` keybinding
- TUI streams agent output in real-time via `@work(thread=True)` worker
- TUI supports cancel mid-stream with Escape (aborts stream, notifies user)
- Created `tests/test_agents.py` with 39 tests covering agents module + CLI command
- 132 total tests, all passing. agents.py 97%, cli.py 100%, config.py 100%, models.py 100%

## Feature Status

| Feature | CLI | TUI | Spec Status |
|---------|-----|-----|-------------|
| Task List View | — | display | VERIFIED |
| Add Task | `crew add` | `a` modal | VERIFIED |
| Delete Task | `crew delete` | `d` confirm | IMPLEMENTED |
| Mark Complete | `crew done` | `x` toggle | IMPLEMENTED |
| Edit Task | `crew edit` | `e` modal | IMPLEMENTED |
| Crew Agents | `crew agent` | `g` picker+stream | IMPLEMENTED |

## Next Steps

1. Run `/constellize:feature:verify` on crew-agents
2. Run `/constellize:feature:verify` on delete-task, mark-task-complete, edit-task
3. Commit all changes
