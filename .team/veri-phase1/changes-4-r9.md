# Changes asked: backend-dev round 9 (2026-12-01)

User decision V-6 (decisions.md): a number starting with 0 is never CREDIT_CARD, any length.
- Test that fails before the change: `081-234-5678 005` must not be CREDIT_CARD, and the phone in it must still be detected as PHONE. Fresh synthetic values only.
- Check Thai digits and no-separator forms too.
- Update docs/annotation-guideline.md and docs/taxonomy.md.
- holdout_v1 (DEV): report PHONE, CREDIT_CARD F1 and hard-negative FPR before and after; do not change labels.
- No other rule changes.

## Done when
`uv run veri-verify` exits 0, work committed on be/veri-phase1, hand-off summary has the numbers. No DoD claim.
