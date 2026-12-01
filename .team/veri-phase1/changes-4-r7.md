# Changes asked: backend-dev round 7 (2026-12-01)

## 1. Review blockers (review-5.md is the review of your r6 work)
- Fix B-17, B-18, B-19, B-21, B-22. Each code fix gets a negative-bypass test that fails before the fix.
- Also fix the `secrets.py` suggestion: weak real passwords (`123456`, `secret`, `pass`) must not be hidden as placeholders.
- Other suggestions: fix only if clearly a bug; say which you skipped.
- B-20 (contract) and V-3 (13-digit card rule) are not yours. Leave the card rule as it is.

## 2. holdout_v1 is now a DEV set (user approved 2026-12-01)
- You may read its rows. Inspect the failing PHONE and BANK_ACCOUNT rows and find the cause before changing code.
- Fix with general rules only. No per-row hacks. Tests use fresh synthetic values, never copied holdout rows.
- Do not change labels to raise a score. List suspected label errors in the hand-off summary instead.
  (B-22 domain replacement is allowed: change only the domain, recompute offsets, record it in the guideline.)
- A fresh blind holdout_v2 will be built later by someone else. Do not create it.

## Done when
- `uv run veri-verify` exits 0; work committed on be/veri-phase1.
- Hand-off summary: holdout_v1 PHONE and BANK_ACCOUNT F1 before and after, suspected label errors, skipped suggestions.
- No DoD claim: v1 numbers are dev numbers.
