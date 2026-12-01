# veri-phase1: resume notes (written 2026-12-01 when the user paused)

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
