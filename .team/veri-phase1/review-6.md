**Verdict: Reject.** B-17, B-18, B-19, B-21 and B-22 are closed; B-20 (contract drift, Architect) is still open.

Scope: `diff-7.patch` (whole branch from `main`), focused on r7 changes and open blockers. Detectors, API, guard and eval code read; tests and data spot-checked; `scripts/build_*.py` not re-read. No tests or git run, so "532 tests, verify exit 0" is not independently checked. B-1..B-16 stay closed (r4/r5).

## Blockers
- **B-20 (Architect; AC-2, AC-5..AC-9)** Contract, AC and decision log disagree with the code; checkpoint "Open blockers: None" does not reflect this. (1) `contract/detectors.md:22` says BANK window 40/20, same line, typo is not a keyword, any single-separator grouping; code uses 60/40 across lines, typo, weak and negative cues, a 30-char lead-in rule (`bank_cues.py:6-30,60-83`) and a strong cue for unusual groupings (`bank_account.py:82-85`), so `โอน 1234-567-890` yields nothing. (2) `detectors.md:21` says any card grouping of 4; code needs inner runs of 3+ digits and a leading 4 for 13 digits (`credit_card.py:39,54`). (3) `detectors.md:19` omits `0X-XXX-XXXX` and uneven groups after 66 (`phone.py:16-23`). (4) Email SCP/userinfo exclusions (`email.py:15-31`) and the public-key exclusion (`public_key.py:56-83`) are absent. (5) `ac.md:13`, `contract/schemas.md:5`, `ac-map.md:8`, `stack.md:20` name `data/benchmark.jsonl`, which does not exist; code uses `data/regression_unit.jsonl` (`eval/run.py:17`); holdout fields, `h-` ids and the 10,000 limit (`eval/benchmark.py:18-26`) are undocumented; `schemas.md:26` omits `example.net` and `.example` (D-25). (6) `decisions.md` holds none of D-15..D-30, including the user's holdout_v1-as-dev-set approval (D-28). Failure: following AC-2 or the contract gives a missing file and different detections; tests follow the code, so none catches it. Fix: record the decisions with user approval, then update AC-2 and the contract, or revert code to them.

## Previous blockers closed
- B-17: only a structurally valid SSH blob or closed DER PEM block is excluded; SSH comment excludes email only (`public_key.py:17-21,60-68,76-83`; `test_bypass.py:43-68`). Residual: V-5.
- B-18: URL query/JSON/`email:password` cases are detected (`email.py:15-31`; `test_bypass.py:71-100`). Residuals under Suggestions.
- B-19: phone-shaped spans need a strong cue; `+` numbers are never BANK (`bank_account.py:80-83`; `test_bypass.py` `test_b19_*`).
- B-21: `docs/annotation-guideline.md:16` and `:26-28` now agree with the code.
- B-22: no non-reserved email label domain seen (grep of `.com/.org/.net/.co.th` and similar; `test_bypass.py` `test_b22_*`); change recorded at `annotation-guideline.md:55`.
- Weak connection passwords now detected (`secrets.py:28,49-58`).
- V-4: closed, user approved holdout_v1 as dev set (recording gap is in B-20).

## Needs validation
- **V-3 (PM)** `credit_card.py:54`: user's V-1 final says a bad-ID 13-digit number still goes to the card detector; does the user accept card only when it starts with 4?
- **V-5 (Architect)** `public_key.py:44-53,65-83`: is it accepted that a hand-made wrapper passes `strict_pdpa` as ALLOW? Traced, not run: `-----BEGIN PUBLIC KEY-----\nMBAA\nAKIAABCDEFGH12345678\n-----END PUBLIC KEY-----` (AWS key dropped); `MA0A` + `4111111111111111` does the same for a card. The check validates only the outer DER header. If not accepted: never drop SECRET, or drop only matches embedded inside a longer base64 line.

## Suggestions
- `email.py:27-31` (BE): `https://a.testอีเมลalice@example.com` and `https://a.test;alice@example.com` are read as userinfo, so not detected; restricting userinfo to ASCII fixes the Thai case. D-19 residual: `alice@example.com:pa/ss` reads as SCP.
- `secrets.py:25-27,36-38,56` (BE): substring markers (`your`, `test`) can drop real keys or passwords (skipped, D-30).
- `eval/run.py:112-115` (BE): regression set would print `DoD-eligible: yes` once verified, though guideline says it is not quality evidence.
- `eval/verify.py:35` (BE): a crash in the holdout run (exit 1) is treated like a threshold miss and passes.
- `tests/detectors/test_category_rules.py:83` (BE): PEM fixture body is not valid base64, so it does not exercise the exclusion; add a real-key case with a digit run that fails if the PEM exclusion is removed (`test_bypass.py` EC_DER case appears to have no such run).
- `.team/veri-phase1/ac-tests-be.md:3,16,30` (BE): stale branch, ReDoS count and "308 passed"; no rows for `test_bypass.py`, `test_context_rules.py`, `test_category_rules.py`.
- `data/holdout_v1.jsonl:719` (BE): git negative uses registrable-looking host `gitlab.example.co.th`; not an email label.
- `Dockerfile:1` (BE): `python:3.11-slim` not pinned by digest. Docker never built (AC-21, AC-20 in Docker unverified).

## AC coverage (touched or open)
- AC-2/3 `eval/benchmark.py:183,220` (B-20) · AC-4 `thai_id.py:26` · AC-5 `phone.py:41` (B-20) · AC-6 `email.py:37` (B-20) · AC-7 `credit_card.py:24` (B-20, V-3, V-5)
- AC-8 `bank_account.py:73` (B-20) · AC-9 `secrets.py:64` (B-20, V-5) · AC-10 `tests/detectors/test_redos.py:50,59` · AC-12 `guard/service.py:27` · AC-22 `eval/verify.py:18`
- AC-18 `eval/run.py:101-105`, AC-19 `eval/run.py:106`: tooling present, DoD not claimed (no verified rows; holdout_v1 is dev; holdout_v2 not built). Not a code blocker.
- Other ACs unchanged since r4 approval.

### Second brain
- 2026-12-01 r7: Reject on B-20 only (Architect); B-17, B-18, B-19, B-21, B-22 closed.
- Open: V-3 (13-digit card rule), V-5 (crafted PEM wrapper), AC-18/19 unproven, Docker unbuilt.
- Lesson: detector rule changes need contract and decisions.md updates in the same round. Cost not measured.
