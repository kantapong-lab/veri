# Changes asked: architect round 4 (2026-12-01)

be/veri-phase1 head 31bf0ab applies V-7, V-8, V-9 (decisions.md; V-9 replaces the V-7/V-8 special cases; backend D-46, D-47).
- Update contract.md, contract/ and ac.md only where now stale (backend points at contract/detectors.md:73-77, limitations.md:27): overlap resolution is now a union per cluster, typed by PRIORITY.
- Remove the D-40 leftover limitation; keep V-7(b) and D-36 (unusually grouped ID with another number before or after is missed) as accepted limitations.
- Check each statement against the code in E:/projects/veri/.worktrees/be-veri-phase1. Code vs decision conflict -> blocker.
- Do not change code, data or decisions.md.
