# Changes asked: backend-dev round 11 (2026-12-01)

User decision D-36 (decisions.md), THAI_ID detector:
1. Keep the existing pattern and behaviour unchanged.
2. Add a second pass: a maximal chain of digit groups on ONE line, joined by runs of space, dash, dot only (after Thai-digit normalization). If the whole chain has exactly 13 digits, passes the checksum and does not start with 0, report THAI_ID over the chain span. Never take a sub-window of a longer chain. No newline, comma, slash, colon.
- No duplicate/overlapping detections with the first pass. Keep matching linear; add ReDoS inputs.
- Tests that fail before the change, fresh synthetic values: `1001 0000 1234 2`, `1001.0000.1234.2`, `1001 - 0000 - 1234 - 2` detected; leading-0 chain, 14-digit chain, newline-split chain not detected by the second pass.
- Update docs/annotation-guideline.md and docs/taxonomy.md.
- holdout_v1 (DEV): report THAI_ID, CREDIT_CARD, PHONE, BANK_ACCOUNT F1 and hard-negative FPR before and after; do not change labels.
- No other rule changes. Report any interaction with card/phone/bank detectors you find.

## Done when
`uv run veri-verify` exits 0, work committed on be/veri-phase1, hand-off summary has the numbers. No DoD claim.
