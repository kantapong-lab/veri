# Changes asked: backend-dev round 14 (2026-12-01)

User decision V-9 (decisions.md): union every cluster of overlapping detections (all types).
- Type: SECRET, else CREDIT_CARD, if present; else the highest priority type under the existing PRIORITY. Touching spans do not merge. The public-key rule stays before the union. Remove code the rule makes dead.
- Tests that fail before the change: the four examples in your r13 brain note, plus a SECRET/CARD overlap still BLOCKs. Fresh synthetic values.
- Re-run your random probe: report any input where a part of a detection is still visible under strict_pdpa (should be none).
- Keep it linear apart from the sort. mask_map round-trips.
- Update docs/annotation-guideline.md and docs/taxonomy.md.
- holdout_v1 (DEV): report F1 for all six types and hard-negative FPR before and after; do not change labels.
- No other rule changes.

## Done when
`uv run veri-verify` exits 0, work committed on be/veri-phase1, hand-off summary has the numbers. No DoD claim.
