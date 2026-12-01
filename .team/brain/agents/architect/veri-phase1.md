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
- check-artifacts: contract files pass; ac.md reports label-regex noise (`[AC-n]`, `[689]`, `[3-7]` unbracketed in backticks), owner PM
