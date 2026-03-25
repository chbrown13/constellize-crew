# Constellize
* To draw lines between stars and make pictures
Agenda
* 4 modules; 2 hours
* specify/implement feature w/ knowledge
* build a text user interface (TUI) in Python (crew)
---generating Python with English and LLMs!
---building toward AI-powered todo list
Module 1: Problem
* AI doesn't remember everything between sessions
* need to stablish knowledge
[-] share slides
[-] video blocking slides (fixed!)
[+] relevant and practical example
* memory bank: five files, each < 200 lines (./llm/memory_bank)
---persistent project knowledge
1. projectbrief.md 
- use LLM to generate rest of memory bank based on project brief!
* currently task view
* establish memory bank [/constellize:memory]
* can use tui-research for pre tasks (i.e., what packages/dependencies needed for this project)
[-] no questions for me :(
Module 2: Specify
* without spec: wrong problem solved, missing edge cases, clashing features
* with: I knows what to build, clear definition of done, edge cses handled
* waterfall (top-down); AI makes cheaper
* specify feature for task list view
* Adversarial Interview (two personas---skeptical tech lead [business] and QA engineer [testability]) -> stronger specification
Module 3: Implement
* Stars (existing code, conventions, memory bank) -> Gaps (new files, new tests, changes needed) -> Generate (spec + stars --> code + tests)
* implement skill reads spec + mem bank, search codebase to star files, identify gaps, generates code nad tests together, adversarial test review (justify tests), runs tests

HW
* implement mark task complete and delete task
* TODO: working crew project with list/add/delete/complete; all tests passing; all specs in /llm/features/
--- uv run pytest --cov -v

git clone crew.bundle
crew.zip