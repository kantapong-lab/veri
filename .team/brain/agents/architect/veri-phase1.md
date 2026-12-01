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
