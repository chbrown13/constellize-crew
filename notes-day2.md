# Constellize Day 2
* Memory Bank drift
---code will evolve, changes will fail to update (automated updates is suggested!)
---stale knowledge == bad output
> /constellize:memory:update -> updates memory bank based on code [code to English translation]
---claude hooks? (automatically run on each session)
* knowledge-based development

Last Night
* CRUD was simple -> one data type, operation, and interaction
* agents are different: LLM integration, five variants w/ different behavior, error handling for external calls,...
---Five agents: research, memo, breakdown, prioritize, report [task system as learning device!]

Questions:
* does it work on maintaining/extending existing codebases? [yes, very well]
* does it work collaboratively (i.e., interview questions, specifications across users?) [not really, see below]
* how can I run this to work the same with OSS model?

[-] implement missing

Four Gates
* what to check after implementing a feature
1. Test Integrity (coverage)
2. Health Check (validation)
3. Deploy-Ready (clean)
4. Maintainability (static analysis checks)
* skill for the four gates! (before deploy / CI/CD)

Module 7: fix and recovery cycle
* gate fails---read output carefully, fix issue, re-run all previous gates, repeat until pass

BrainTrust? testing LLMs for why questions differ/non-determinism
- minimuze badness vs maximize goodness
- will be variability in quality
---how to teach agents to do jobs (instructional design, examples, etc.)
** all about knowledge in the end!

LLMs: language calculation
- exponential

Agents vs Skills
* skills invoke agents when applicable to automate tasks
* agents are aware of skills
* agents contribute to authorship of documents (Description of people in roles)
* skills and personas are intermixed

building an application with AI vs using AI in the application