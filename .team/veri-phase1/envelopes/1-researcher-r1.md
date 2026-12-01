Task: veri-phase1  Brain: .team/brain
Don't touch: source files, tests
Shared files you may not write (a guard blocks them; report in your hand-off instead): docs/strategy.md, docs/architecture/overview.html, docs/architecture/README.md, docs/plan/<task>-gantt.html, docs/design/screen-map.html, docs/design-system/tokens.css
Final message (silent execution): on success (`status: done`, no blockers, checks passed) output ONLY the one-line JSON hand-off block, no prose; results, paths and details go in the JSON (`summary` ≤ 1 line) and the files. Prose (≤ 8 lines, ≤ 1,200 characters) only on an error, `blocked`/`not-ready`, or a decision the Orchestrator or user must make, with blockers `B-n`. Then the one-line JSON hand-off block. Do not Read handoff.schema.json; copy this shape and run validate-handoff.mjs on the file. Add `"failure_kind":"environment"` only if the environment (docker, Node version, rate limit, credential) stopped you, not your work.
Goal: Research the request: options and trade-offs, constraints, the must-not-miss items; write brief.md with the level reached.
Done when: brief.md exists and the hand-off validates
Read: E:/projects/veri/.worktrees/feature-veri-phase1/.team/veri-phase1/request.md
Write: E:/projects/veri/.worktrees/feature-veri-phase1/.team/veri-phase1/brief.md, E:/projects/veri/.worktrees/feature-veri-phase1/.team/veri-phase1/brief/, E:/projects/veri/.worktrees/feature-veri-phase1/.team/veri-phase1/handoff/1-researcher-r1.json, .team/brain/agents/researcher/veri-phase1.md
Hand-off shape: {"role":"researcher","task":"veri-phase1","step":"1","round":1,"status":"done","paths_written":["<path>"],"blockers":[],"quality_checks":{"passed":true,"failed":[]},"summary":"one line"}
