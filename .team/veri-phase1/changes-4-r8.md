# Changes asked: backend-dev round 8 (2026-12-01)

User decisions, binding (decisions.md, V-3 and V-5):
1. V-3: reject D-18. A 13-digit number that fails the Thai ID checksum is judged by the same card conditions as 14-19 digits (grouping, Luhn); no leading-4 requirement. A number passing the ID checksum stays THAI_ID, never CREDIT_CARD.
2. V-5: a PUBLIC KEY block or SSH key never suppresses SECRET, CREDIT_CARD, THAI_ID, PHONE or BANK_ACCOUNT. Only EMAIL may be suppressed there.

For each: a test that fails before the change. Include the reviewer's crafted cases from review-6.md V-5.
Update docs/annotation-guideline.md and docs/taxonomy.md to match. holdout_v1 (DEV): report PHONE, BANK_ACCOUNT, CREDIT_CARD, SECRET F1 and hard-negative FPR before and after; list rows whose labels now contradict V-3, do not change labels.
Do not add other rule changes.

## Done when
`uv run veri-verify` exits 0, work committed on be/veri-phase1, hand-off summary has the numbers. No DoD claim.
