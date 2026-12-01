# veri-phase1 architect note

## 2026-12-01 round 1
- Done: contract index plus parts (stack, detectors, schemas, endpoints/guard-input, endpoints/healthz, ownership, ac-map), ADR 0002 (technical)
- Stack: Python 3.11, FastAPI, uvicorn, uv, pytest (user-decided); stdlib `re` detection; packages `veri.detectors`, `veri.guard`, `veri.api`, `veri.eval`; JSONL audit file; no DB, nothing bought
- Decisions: see hand-off D-1..D-10 (BLOCK returns empty text; per-detection `action`; `profile` default `strict_pdpa`; benchmark `tags`; audit fail-open; overlap priority; 413 for oversize; eval scores all rows, DoD only with `--require-verified`)
- Files: `.team/veri-phase1/contract.md`, `.team/veri-phase1/contract/**`, `docs/adr/0002-phase1-stack-and-detector-architecture.md`
- Blocker B-1: FastAPI has no `docs/stacks/` note and no practices file; Researcher stack-note needed before the contract is final
- diagrams: none needed (single process, no datastore beyond a log file, no third party)
- deploy.md: absent, runtime-match check N/A
- Open: O-1 audit of rejected requests; O-2 user to confirm `tags` and the `profile` default; O-3 raw-text logging mode not built
- (r2 below resolves B-1)
- check-artifacts: contract files pass; ac.md reports label-regex noise (`[AC-n]`, `[689]`, `[3-7]` unbracketed in backticks), owner PM

## 2026-12-01 round 2
- B-1 resolved: read `docs/stacks/fastapi.md` (0.165.0, rules mostly verify-tagged)
- Contract adjusted only where the note differed: serve target `veri.api.app:app` (was a factory flag), per-write append-mode audit file with lock, `requires-python >=3.11`, exact FastAPI pin in `uv.lock`, no linter
- Unchanged and consistent with the note: sync `def` handler, own 413 check, custom exception handlers, Pydantic v2, health path
- D-5, D-6, D-8, D-10 stay proposals for the user; ADR 0002 unchanged
- D-5, D-6, D-8, D-10 user-confirmed; marked in contract parts and ADR 0002 (O-2 closed)

## 2026-12-01 round 3 (close B-20)
- Aligned contract parts and ac.md (AC-2, AC-3, AC-5..AC-9, AC-18, AC-19, AC-22) with `be/veri-phase1` c647654 (read statically, no tests run) and decisions.md (V-3, V-5, V-6, D-15..D-30, B-23)
- New part `contract/limitations.md`; endpoint pages checked against the API code, no drift, unchanged
- Stack unchanged (Python 3.11, FastAPI, stdlib `re`); build everything
- D-8 widened (V-2 family tags, holdout tags, holdout fields); D-10 narrowed by D-28 (DoD only on blind holdout_v2)
- D-33 limitations in own part; D-34 contract states the decided rule where code differs; D-35 single-stage Docker image recorded, verify stage dropped
- diagrams: none needed (single process, no datastore beyond a log file, no third party)
- Open B-24 (owner PM): `secrets.py` skips any password containing your/example/dummy/changeme/placeholder or 6+ repeats; decision lists exact words
- PM follow-up, limitation not blocker: checksum-valid ID outside 1-4-5-2-1 grouping is not detected (grouping in contract since r1, V-1 is about card precedence); AC-4 unchanged
- BE follow-ups, not blockers: README.md missing; `veri-eval` does not check `verified_by`; `verify.py:40` note predates D-28; docs/taxonomy.md cites ADR 0002 for detector rules it does not hold
- ADR 0001 "DoD only after review" is narrowed by D-28, not contradicted; no new ADR

## 2026-12-01 round 3 follow-up (user decided B-24 and D-36)
- Aligned with `be/veri-phase1` 5d7d8eb (static read, no tests run): contract.md, detectors, limitations, ac-map, AC-4
- B-24 closed: only the five exact connection passwords are exempt; code matches. AC-9 already said so
- D-36 (user) replaces the architect r3 limitation of the same id: second-pass THAI_ID; code matches
- New limitations: unusually grouped ID next to another number missed; second-pass THAI_ID replaces PHONE or BANK_ACCOUNT (D-40), leaving `+` of `+66` or a parenthesised prefix unmasked; checksum-passing unrelated chains over-mask
- ReDoS rule reworded: the ID chain pattern is unbounded but over disjoint classes
- D-34 dropped (its conflict is closed); no open blocker; diagrams: none needed (no component or datastore change)

## 2026-12-01 round 4 (V-9 overlap union)
- Aligned with `be/veri-phase1` 31bf0ab (static read, no tests run): contract.md, detectors, limitations, guard-input, ac-map, ac.md overlap note
- Code matches V-9: touching spans stay separate, same-type overlaps union (D-47), type from existing PRIORITY so SECRET and CREDIT_CARD stay BLOCK, public-key email drop runs first; no conflict
- D-40 leftover limitation removed; V-7(b) moved to the accepted table beside D-36; B-23 row reworded for the union
- Only `registry.py` and `thai_id.py` (refactor) changed under `src/` since 5d7d8eb
- D-48 ac.md gets a V-9 note, no new AC id; D-49 no new ADR (ADR 0002 priority and no-nesting still hold)
- diagrams: none needed (no component or datastore change)
