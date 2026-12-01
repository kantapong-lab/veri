# Checkpoint: veri-phase1
Updated: step 6 · round 5

## Goal
VERI Phase 1: Thai PII/secret regex guardrail (Layer 1) with taxonomy, 500-sample benchmark, FastAPI POST /v1/guard/input, monitor and strict_pdpa profiles, CPU Docker, one-command eval. See decisions in session.

## Run profile
lane: feature · skipped 3b, 3c, 3d, designer, frontend-dev

## Status
test-gate: skipped (no test_command); user ran `uv run veri-verify` by hand: pass
base: main
route: feature · intake: 0 asked
owner: both
next: PAUSED by user 2026-12-01. Human gate rejected (holdout benchmark first); r6 fixes committed on be/veri-phase1 but NOT merged into feature/veri-phase1. Resume: see RESUME.md
gate 2b passed · user: "Approve" · 2026-12-01

## Decisions in force
D-5 per-detection action, D-6 default profile strict_pdpa, D-8 + hn_* tags, D-10 DoD only from --require-verified; V-1 13-digit is THAI_ID only if ID checksum passes, else other detectors. Full list: decisions.md

## Loop counters
6:code-reviewer 2/3

## Open blockers
- B-17 · - · BE · rounds open 1
- B-18 · - · BE · rounds open 1
- B-19 · - · BE · rounds open 1
- B-20 · - · Architect · rounds open 1
- B-21 · - · Docs · rounds open 1
- B-22 · - · BE · rounds open 1
- V-3 · - · PM · rounds open 1
- V-4 · - · PM · rounds open 1

## History
- earlier rounds, one line each in rounds/: earlier rounds, one line each in rounds/ and human gate
- step 4 r5: holdout tooling done, commit e84d0e2; 338 tests pass, veri-verify exit 0; no holdout data written [4-r5]
- step 4 r6: Fixes committed 723d896; 410 tests pass, veri-verify exit 0. One holdout run: PHONE F1 0.918 and BANK F1 0.874 still und [4-r6]
- step 6 r5: Reject: public-key and email exclusions leak PII/secrets, 66-phone misclassified, contract/docs/holdout drift; tests not [6-r5]

[4-r5]: rounds/4-r5.md
[4-r6]: rounds/4-r6.md
[6-r5]: rounds/6-r5.md
