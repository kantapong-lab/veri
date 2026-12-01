# veri-phase1: resume notes (written 2026-12-01 when the user paused)

## CLOSED 2026-12-01 (supersedes everything below)
- Human gate: user approved feature/veri-phase1; muffy closed the task (efb9e99). DoD NOT MET. Release notes and Deploy hand-off: release-notes.md.
- Not done: commit untracked docs/ (adr, api, plan, stacks, strategy.md); merge to main; test_command; ac-tests-be.md and contract/limitations.md stale.

## holdout_v2 scored ONCE, DoD FAILED
- All 1,002 rows verified by KantaP (no label changed). Scored at HEAD 24bfbd7 (code = be 31bf0ab); full output holdout-v2-eval.txt, exit 1.
- Fail: BANK_ACCOUNT F1 0.912 < 0.92; hard-negative FPR 0.033 (10/300) >= 0.03. Pass: THAI_ID .988, PHONE .950, EMAIL 1.000, CREDIT_CARD .947, SECRET .944.
- DO NOT rerun on v2, edit its labels, read its failing rows or tune from this result. Any fix from it makes v2 a dev set; a DoD claim then needs a blind, verified holdout_v3.
- Decided: the user accepted this as the Phase 1 result, DoD NOT MET; fixes later with a new blind v3. Docker test passed (user run: healthz, MASK, p95 20.79 ms, non-root, audit log); fresh-machine time under 15 min not reported. Later: whether veri-verify should include the verified holdout.

## Older: holdout_v2 generated, unverified
- data/holdout_v2.jsonl (1,002 rows, 450/150/300/102, verified=false) from 6 blind writers (brief holdout-v2-brief.md). Assembled with scripts/build_holdout.py with SPLIT overridden to holdout_v2; no detector was run on it.
- DO NOT run veri-eval, a detector or any tuning on v2, and let no dev agent read it, until the user has verified labels. Code is frozen at be head 31bf0ab.
- Review files: holdout-v2-review/ (00-flagged.md first: 8 hard negatives whose digits pass a checksum). Never set verified=true without the user's own statement and reviewer name.
- To record a review: `uv run python .team/veri-phase1/holdout-v2-apply.py --verified <ids,domains,all> --reviewer <name>` (dry run; add --write). Tested by dry runs only.

## Older: review r14 APPROVED, detector code frozen for holdout_v2
- be head 31bf0ab merged; veri-verify on feature/veri-phase1: 670 passed, PASS. User decisions V-7..V-9 applied.
- Waiting on the user: who writes holdout_v2 (recommended: fresh subagents, neutral brief the user approves first, no detector code, v1 rows, taxonomy or annotation-guideline).
- Human gate asked, NOT answered. Untracked docs/adr, docs/plan, docs/stacks, docs/strategy.md need committing. Docker untested, no test_command, ac-tests-be.md stale.

## Older: review r11 APPROVED
- feature/veri-phase1 has be head 5d7d8eb merged; veri-verify rerun on feature: 632 passed, PASS.
- User decided V-3, V-5, V-6, B-23, B-24, D-36, D-15..D-30 (decisions.md).
- Waiting on the user: V-7 (second-pass THAI_ID drops an overlapping PHONE/EMAIL whole; reproduced). The muffy Human gate is asked but NOT answered; do not answer it for the user.
- Still not done: holdout_v2 (blind; generator brief must not copy the detector's format lists from annotation-guideline.md; ask who writes it), user label verification, Docker test, test_command.
- muffy review round numbers were off by one; r7 files renamed to r11 by hand.

## Update 2026-12-01, after resume (older)
- User approved: holdout_v1 is a DEV set; build a fresh blind holdout_v2 for DoD; user verifies v2 labels.
- backend-dev r7 done (be/veri-phase1 head 7df39a5): reports 532 tests, verify exit 0, v1 dev F1 PHONE 0.996, BANK 0.999 (tuned on v1, not evidence).
- Review r7: B-17,18,19,21,22 closed; B-20 (contract drift, Architect) open. muffy saved it as review-6.md / handoff r6 (round numbering is off by one), so `next.mjs step` asks for a duplicate r7 review: do NOT re-pipe it (counter is 3/3, another reject on B-20 may escalate).
- Waiting on the user, one at a time: V-3 (accept D-18, 13-digit card only if it starts with 4; asked), V-5 (crafted PUBLIC KEY wrapper can hide a key/card), then confirm D-15..D-30 for the contract.
- After that: architect fixes B-20 (and backend-dev if V-3/V-5 change code), review, then holdout_v2 only after detector code is frozen, written by generators that see docs/annotation-guideline.md but no detector code and no v1 rows, reserved email domains.

## Where things are
- Worktrees: feature = E:/projects/veri/.worktrees/feature-veri-phase1 (branch feature/veri-phase1, reviewed through round 4); backend = E:/projects/veri/.worktrees/be-veri-phase1 (branch be/veri-phase1, clean). Muffy 2.1.6 installed (devops agent retired; backend-dev owns Dockerfile).
- be/veri-phase1 commits after the last review: e84d0e2 holdout tooling + rename benchmark.jsonl -> regression_unit.jsonl; 31dda77 data/holdout_v1.jsonl as generated (1,002 rows, unverified); 723d896 category detector fixes. These are NOT merged into the feature worktree and NOT reviewed (reviewer approved only up to 21d0bba).
- Human gate (step 10) was answered Reject with reason "add holdout benchmark first"; the lane stopped at "ask what to change". Re-enter with `node next.mjs step veri-phase1` after the rework, or re-run review.
- Test gate is skipped in muffy (no test_command in .team/config.json); set `{"test_command": "uv run veri-verify"}` or run it by hand.

## Holdout results after fixes (aggregate, all rows unverified)
THAI_ID 0.994, EMAIL 0.994, CREDIT_CARD 0.998, SECRET 0.994, PHONE 0.918 (recall 0.852, regressed from 0.937), BANK_ACCOUNT 0.874 (precision 0.847, FP 79, recall 0.903). Hard-negative FPR 0.017. Micro F1 0.947. Composition ok (450/150/300/102).
Suspect (unconfirmed): bank-context detector now takes phone numbers (PHONE FN 84, BANK FP 79). Only checkable by reading the failing rows.

## Pending user decision
Treat holdout_v1 as a DEV set (it is contaminated by the aggregate numbers given to backend-dev), let backend-dev inspect failing PHONE/BANK rows and fix, then build holdout_v2 with fresh blind generators and use only that for DoD after the user verifies labels. User paused before answering.

## Not done / not verified
- DoD not claimable: 0/1002 holdout rows and 0/500 regression rows have verified=true; veri-eval --require-verified exits 3.
- Docker image never built or run (user will test: build, /healthz, POST /v1/guard/input, veri-latency --url, non-root, audit log).
- Open items from review: python:3.11-slim tag not pinned; chunked bodies skip the Content-Length 413 check.
- Blind generators: scripts are in the session scratchpad (gen_values.py, holdout_in/, holdout_gen/), may be cleared; rebuild with scripts/build_holdout.py. Generated EMAILs came from word lists; multi rows reuse filler clauses.
- review-2/3 files record rounds out of order (orchestrator piped a review twice).
