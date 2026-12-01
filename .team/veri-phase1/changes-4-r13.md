# Changes asked: backend-dev round 13 (2026-12-01)

User decision V-8 (decisions.md): apply the r12 union rule (D-42, D-44) to every THAI_ID, first pass included. This replaces D-43.
- Tests that fail before the change, fresh synthetic values: `1001000012342@example.com` and `1-0010-00012-34-2@example.com` leave nothing of the address visible in sanitized_text; a card/secret overlap still BLOCKs.
- No other rule changes. Update docs/annotation-guideline.md and docs/taxonomy.md.
- holdout_v1 (DEV): report THAI_ID, PHONE, EMAIL, BANK_ACCOUNT F1 and hard-negative FPR before and after; do not change labels.
- List any other case where a detected part can still stay visible after overlap resolution (other type pairs); report only, do not change.

## Done when
`uv run veri-verify` exits 0, work committed on be/veri-phase1, hand-off summary has the numbers. No DoD claim.
