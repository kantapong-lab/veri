**Verdict: Approve.** B-20 closed; V-3, V-5 and B-24 implemented and tested; no open blockers.

Scope: r8 to r11 changes, read from `diff-11.patch` (whole branch), plus current contract, `ac.md`, `decisions.md`. Detector code compared with `contract/detectors.md`. API, guard and eval not changed by r8-r11 (per BE hand-offs) and not re-read. JSONL rows, `uv.lock` and `scripts/` not re-read. pytest, `veri-verify` and git not run by me: "verify 0" is not independently checked.

## Blockers
None.

## Previous blockers and questions
- **B-20 closed**: (1) bank rules `contract/detectors.md:55-60`; (2) card `:46-49`; (3) phone `:34,36`; (4) email and public key `:40-43,71`; (5) datasets, holdout fields, reserved domains `ac.md:13`, `contract/schemas.md:8,20-22,28-37,52`, `ac-map.md:8`, `stack.md:20`; (6) D-15..D-30 and user rulings recorded `decisions.md:29-37`.
- **V-3 closed**: no leading-4 rule; ID-valid 13 digits excluded `credit_card.py:58`; `test_category_rules.py:156`.
- **V-5 closed**: only EMAIL dropped, SSH lines only, no PEM exclusion `public_key.py:51-54`; `test_public_key.py:46-80`.
- **V-6 / B-23**: leading 0 never a card `credit_card.py:31`; `test_credit_card.py:88`; later-group case accepted by user.
- **B-24 closed**: exact lowercased password set `secrets.py:28,49-51`; `test_category_rules.py:58-78`.
- **D-36**: second pass matches the decision (separators ASCII space, `-`, `.`; whole chain; 13 digits; checksum; no leading 0) `thai_id.py:18,44-49`; disjoint classes, linear; `test_thai_id.py:56-86`, `test_redos.py`.
- Comment rule: grep of added lines found no `#` comments in code, Dockerfile or pyproject.

## Needs validation
- **V-7 (PM)** `contract/limitations.md:27,29`, `docs/annotation-guideline.md:28`: does the user accept these two second-pass behaviours, or should the rule change? (a) D-40: a THAI_ID chain drops an overlapping PHONE or EMAIL whole, leaving `+`, `(081)` or the rest of the address unmasked (traced, not run: `(081) 234 5678 NNNNNN` where the chain after `)` passes the checksum). (b) An unusually grouped ID preceded by another number in the same chain is missed. D-36 names only the "followed by" case; the contract says these were not put to the user, while the guideline lists "preceded" as already accepted.

## Suggestions
- `.team/veri-phase1/ac-tests-be.md:16,30` (BE): stale, second round flagged. Says 20 adversarial inputs (now 30 detector, 5 public key, 1 full scan) and "308 passed" (r10 reported 584). Rows do not name `test_category_rules.py`, `test_public_key.py`, `test_bypass.py`, `test_context_rules.py`.
- `tests/detectors/test_thai_id.py:84` (BE): add NBSP and en dash (named by D-38) to the joiner list, and a leading Thai zero case for the second pass.
- `tests/detectors/test_registry.py:22` (BE): no test seen for a second-pass THAI_ID beating PHONE or BANK_ACCOUNT (D-40); only the first-pass grouping is covered.
- `docs/taxonomy.md:33` (BE): D-40 note omits the dropped EMAIL and the parenthesised-prefix leftover.
- `src/veri/eval/verify.py:35` (BE): a holdout run crashing with exit 1 still passes (listed in `limitations.md`, not put to the user).
- Comment rule reading (BE): module and class docstrings (e.g. `thai_id.py:1`) treated as allowed, as in earlier rounds that rejected only `#` comments.

## AC coverage
- AC-1 `docs/taxonomy.md:7` · AC-2/3 `eval/benchmark.py:183,220` · AC-4 `thai_id.py:44` · AC-5 `phone.py:41` · AC-6 `email.py:37` · AC-7 `credit_card.py:25`
- AC-8 `bank_account.py:73` · AC-9 `secrets.py:57`, `public_key.py:51` · AC-10 `tests/detectors/test_redos.py:63` · AC-11 `api/routes.py:34` · AC-12 `guard/service.py:27`
- AC-13 `guard/service.py:40` · AC-14 `guard/profiles.py:44` · AC-15 `api/app.py:24,65`, `api/routes.py:40` · AC-16 `api/routes.py:68` · AC-17 `api/audit.py:30`
- AC-18 `eval/run.py:101-105` · AC-19 `eval/run.py:106` · AC-20 `eval/latency.py:92` · AC-21 `Dockerfile:1,22,27` · AC-22 `eval/verify.py:18`
- Unproven, not code blockers: AC-18/19 (no verified rows, holdout_v2 not built); AC-21 and Docker part of AC-20 (image never built).

### Second brain
- 2026-12-01 r11: Approve. B-20 closed; V-3, V-5, V-6, B-24, D-36 verified against code and contract by reading; tests not run.
- Open: V-7 (second-pass leftovers, PM), stale `ac-tests-be.md`, AC-18/19 unproven, Docker unbuilt.
- Decision: V-7 not blocking; behaviour is disclosed in `limitations.md`. Cost not measured.
