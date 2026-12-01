# Changes asked: backend-dev round 10 (2026-12-01)

User decision B-24 (decisions.md): in secrets.py `_is_placeholder_password`, keep only the exact case-insensitive match of the five placeholder passwords (D-19). Remove the substring markers and the repeated-character exemption.
- Tests that fail before the change: `postgres://u:Zk9yourQ7@db/x` and `postgres://u:aaaaaa9!K@db/x` are SECRET; each of the five exact words (any case) is still not.
- Fix any docs/taxonomy.md or docs/annotation-guideline.md text that now disagrees.
- Do not touch API-key placeholder logic or any other rule.
- holdout_v1 (DEV): report SECRET F1 and hard-negative FPR before and after; list rows whose labels now contradict, do not change labels.

## Done when
`uv run veri-verify` exits 0, work committed on be/veri-phase1, hand-off summary has the numbers. No DoD claim.
