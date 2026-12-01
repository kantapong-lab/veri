**Verdict: Approve.** V-7/V-8/V-9 overlap union and guard masking match decisions, contract and ac.md; no blockers.

Scope: r12-r14 changes (`registry.py`, `thai_id.py`, overlap/ID/ReDoS tests, taxonomy, guideline, contract overlap text), plus `masking.py`, `profiles.py`, `service.py`, `public_key.py`, `metrics.py` as dependants. Read from current files; `diff-14.patch` is whole-branch, only partly read. Other files not re-read. No tests, `veri-verify` or git run: "verify 0, 670 tests", DEV F1 and "400k probe 0 visible" are BE claims, unchecked.

## Blockers
None.

## Verified by reading
- Cluster: direct or chained overlap merges, touching stays separate (`registry.py:36-40`); test `test_overlap.py:73-89`.
- Union: earliest start to latest end, type by PRIORITY, confidence = highest within winning type (`registry.py:44-48`; V-9, D-46, D-47).
- Public key email drop runs before union (`registry.py:60`; `contract/detectors.md:75`).
- Action never weaker: SECRET, CREDIT_CARD rank first (`registry.py:22-29`), so `service.py:36` still returns BLOCK; BLOCK returns empty text and mask_map (`service.py:42-43`).
- Masking: input sorted and non-overlapping, so `masking.py:17-28` hides the whole union and restore stays exact; tests `test_overlap.py:30-38`, `test_id_overlap.py:55-85`.
- No `resolve` reference found in `*.py`. Merge is sort plus linear passes; timing test `test_redos.py:75`.
- Comment rule: no `#` comment lines found in `src`, `tests`, `scripts` Python.

## Previous items (r11)
- V-7 closed by user decisions V-7, V-8, V-9.
- Second-pass ID beating PHONE test covered (`test_id_overlap.py:11-12`); BANK_ACCOUNT has first-pass coverage only (`test_registry.py:22`).
- `taxonomy.md` D-40 note superseded by `docs/taxonomy.md:24-28,36`.
- `verify.py` holdout crash still listed, `limitations.md:36`.

## Suggestions
- `.team/veri-phase1/ac-tests-be.md:16,30` (BE): stale, third round flagged.
- `tests/detectors/test_thai_id.py:84` (BE): joiner list still lacks no-break space and en dash (D-38).
- `tests/detectors/test_registry.py:34` (BE): D-47 same-type case should use mixed confidences.
- `tests/guard/test_overlap.py` (BE): add a case proving a suppressed SSH-line email takes no part in a union.
- `docs/adr/0002-phase1-stack-and-detector-architecture.md:15` (Architect): should name the V-9 union.
- `docs/taxonomy.md:5` (Architect): cites `docs/adr/`, which git status at session start showed untracked; commit it before merge.

## AC coverage
- Touched: AC-4 `thai_id.py:54`, `registry.py:51` · AC-5..AC-9 `registry.py:44-60` · AC-10 `test_redos.py:63,75` · AC-12 `service.py:27`, `masking.py:7` · AC-13/14 `service.py:40`
- Kept from r11: AC-1..3, AC-11, AC-15..22.
- Unproven, not code blockers: AC-18/19 (no verified holdout_v2); AC-21 and Docker part of AC-20 (image never built).
