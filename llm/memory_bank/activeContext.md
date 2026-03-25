# Active Context

Last updated: 2026-03-25

## Current Focus

All core CRUD features verified. Crew Agents implemented. 132 tests passing.

## Feature Status

| Feature | CLI | TUI | Status |
|---------|-----|-----|--------|
| Task List View | — | display | VERIFIED |
| Add Task | `crew add` | `a` modal | VERIFIED |
| Delete Task | `crew delete` | `d` confirm | VERIFIED |
| Mark Complete | `crew done` | `x` toggle | VERIFIED |
| Edit Task | `crew edit` | `e` modal | VERIFIED |
| Crew Agents | `crew agent` | `g` picker+stream | IMPLEMENTED |

## Next Steps

1. Run `/constellize:feature:verify` on crew-agents
2. Commit all changes
3. Consider sorting/filtering or task detail view
