# Changes asked: architect round 3 (2026-12-01) — close B-20

Make the contract and AC say what the code on be/veri-phase1 (head c647654, worktree E:/projects/veri/.worktrees/be-veri-phase1) does. Do not change code or data.
- Fix every item listed under B-20 in review-6.md.
- Then apply the later user decisions in decisions.md: V-3 (D-18 rejected), V-5 (only EMAIL suppressed, SSH key line), V-6 (0-prefix is never a card), D-15..D-30 as approved, B-23 known limitation.
- Check each statement against the code, not only against review text (the card and public-key rules changed after that review).
- AC-2 and every mention of data/benchmark.jsonl -> data/regression_unit.jsonl; document the holdout schema; holdout_v1 is a DEV set, DoD only from a fresh blind holdout_v2 with user-verified labels.
- State the accepted risks plainly (limitations).
- If code and a user decision disagree, report it as a blocker; do not write the code's behaviour over the decision.
