# Changes asked: backend-dev round 12 (2026-12-01)

User decision V-7 (decisions.md): when a second-pass THAI_ID partially overlaps another detection, emit one detection covering the union of all overlapping spans, type THAI_ID.
- Safety constraint: never lower the resulting action. If any overlapping detection is a type that strict_pdpa BLOCKs (CREDIT_CARD, SECRET), the union keeps that blocking type, not THAI_ID. Record this as a decision and report it.
- Chains of overlaps are merged transitively. First-pass THAI_ID behaviour and all other priorities unchanged. mask_map must round-trip the union text.
- Tests that fail before the change, fresh synthetic values: `(081) 234 5678 000008` and `1001 000 000000@example.com` leave nothing of the phone or email visible in sanitized_text; a card/secret overlap still BLOCKs.
- Keep matching linear. Update docs/annotation-guideline.md and docs/taxonomy.md (D-40 note).
- Also refresh nothing else.
- holdout_v1 (DEV): report THAI_ID, PHONE, EMAIL F1 and hard-negative FPR before and after; do not change labels.

## Done when
`uv run veri-verify` exits 0, work committed on be/veri-phase1, hand-off summary has the numbers. No DoD claim.
