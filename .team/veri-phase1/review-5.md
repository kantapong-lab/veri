**Verdict: Reject.** Detector rules added in r6 let PII and secrets pass `strict_pdpa` unmasked.

Scope: `be/veri-phase1` (r6, 723d896 per RESUME.md; not merged into feature), changes after the r4 approval. Code paths below are in `E:/projects/veri/.worktrees/be-veri-phase1/`. Read and traced only: no tests run, no git. Key patch lines spot-checked against that worktree. B-1..B-16 stay closed.

## Blockers
- **B-17 (BE, security; AC-7, AC-9, AC-12)** `src/veri/detectors/public_key.py:21-23`, `registry.py:48-50`: public key filter fails open. `end = e.end() if e else len(text)` plus `found = [d for d in found if not any(a <= d.start and d.end <= b ...)]`. Input `-----BEGIN PUBLIC KEY-----\ncard 4111 1111 1111 1111` yields no detections, so ALLOW; every ID, card, token or private key after an unterminated header is dropped. A terminated block with arbitrary content between BEGIN/END does the same. The SSH comment `(?: [^\s]{1,100})?` (line 8) also hides a token: `ssh-rsa AAAAAAAAAAAAAAAAAAAA ghp_<36 chars>`. No guard: filter runs over all types before `resolve`. Fix: no end-of-text fallback; suppress only a terminated block whose body is key base64 and whitespace; never suppress SECRET/CARD/ID found in a comment; add negative-bypass tests.
- **B-18 (BE, security; AC-6, AC-12)** `src/veri/detectors/email.py:24-27`: `return "://" in token` drops any email whose whitespace-free prefix holds a URL, not only userinfo. `https://app.example.test/join?email=alice@example.com` and `{"site":"https://a.test","mail":"alice@example.com"}` return nothing, so ALLOW. Lines 15, 20-21: `_SCP_PATH` (`:[A-Za-z0-9_~/.-]`) also drops `alice@example.com:Passw0rd` (email:password list). No other detector covers email. Tests (`tests/detectors/test_category_rules.py:20-37`) lack these cases. Fix: userinfo only if no `/ ? # " ' ,` lies between `://` and the match; SCP only for a real `user@host:path` shape (e.g. a path with `/` or `.git`, or a git/scp command form).
- **B-19 (BE; AC-5, docs)** `src/veri/detectors/bank_account.py:75-78`, `registry.py:27-28`: weak-only phone guard covers only 10 digits starting `0`. `โอนให้ +66812345678`: `66812345678` matches the 10-12 digit bank pattern, weak `โอน` accepts it, BANK_ACCOUNT outranks PHONE, so PHONE is dropped and `+` stays unmasked. This makes `docs/taxonomy.md:13` and `:32` ("phone-shaped number with only weak context is left to PHONE") untrue. Tests cover only `0812345678`. Fix: apply the guard to any span the phone rule matches, including 66 forms; add tests.
- **B-20 (Architect)** `.team/veri-phase1/contract/detectors.md:21-22`, `contract/schemas.md:5,11-19,28`, `contract/ac-map.md:8`, `ac.md:13`: contract and code disagree. Contract says BANK window 40/20 on the same line and a typo is not a keyword; code uses 60/40 across single newlines, typos and weak keywords (`bank_account.py:29-45,63-70`). 13-digit cards now need a leading 4 (`credit_card.py:54`). Email, secret and public-key exclusions are absent. Contract and AC-2 name `data/benchmark.jsonl`; code uses `data/regression_unit.jsonl` (`eval/run.py:17`); holdout fields, `h-` ids and 10,000 limit are undocumented (`eval/benchmark.py:15-20,126`). D-15..D-20 are not in `decisions.md`. Fix: record the decisions with the user's approval, update AC-2 and contract.
- **B-21 (Docs)** `docs/annotation-guideline.md:16` says 40 before / 20 after, same line; `:20` says 60/40. Line 26 says a bad-checksum 13-digit Luhn pass is CREDIT_CARD; line 27 says only with leading 4. Labellers cannot follow both. Fix: delete or correct lines 16 and 26.
- **B-22 (BE)** `data/holdout_v1.jsonl:10,16,52,62,83,118,127` (more rows): emails on `lumaworks.co.th`, `ratchada-corp.com`, `sunriselogistic-th.co.th`, `tarnwatt.net`, `silvercrest.io` etc., while `docs/annotation-guideline.md:39` allows only `example.com`, `example.org`, `.test` and `contract/schemas.md:26` requires no real data. Registrable domains may belong to real parties. Fix: reserved domains in holdout_v2 (recompute offsets) or in v1 with the change recorded against D-15; do not leave the rule untrue.

## Needs validation
- **V-3 (PM)** `credit_card.py:54`: user's V-1 final says a bad-ID 13-digit number still goes to the other detectors, card included; does the user accept D-18 (card only if it starts with 4)?
- **V-4 (PM)** `docs/annotation-guideline.md:46-49`: RESUME.md calls holdout_v1 contaminated (aggregates given to backend-dev); will it be a dev set with holdout_v2 for DoD?

## Open acceptance status (not a code blocker)
- AC-18 is not met or proven: holdout PHONE F1 0.918 and BANK 0.874 (< 0.92), 0 rows verified. Hand-off `4-backend-dev-r6.json` lists AC-18/AC-19 in `ac_ids_done` while its summary states the miss; record them as "tooling done, threshold unmet/unverified". FPR 0.017 is also unverified.

## Suggestions
- `eval/run.py:17,112-115`, `verify.py:19-39` (BE): default eval scores the co-authored regression set and would print `DoD-eligible: yes` once its rows are verified, though guideline line 47 says it is not quality evidence. Holdout exit 2 (invalid file) is also ignored.
- `bank_account.py:39-42,80-81` (BE): unbounded `order`/`phone`/`sku` match inside words (`border`); a closer trailing cue hides a real account (`บัญชีของคุณสมชาย ใจดี คือ 1234567890 โทรยืนยันด้วย` returns nothing). Strong context also turns a nearby phone into BANK (`account manager 0812345678`); possible PHONE recall cause, unconfirmed. Reproduce with fresh synthetic cases, not holdout rows.
- `secrets.py:25-30,55-58` (BE): `123456`, `secret`, `pass` treated as placeholders hides weak real credentials (`postgres://admin:123456@prod-db/app`); `test`/`your` substring markers can drop real keys.
- `tests/detectors/test_redos.py` (BE): add `public_key_spans` adversarial input.
- `.team/veri-phase1/ac-tests-be.md:30` (BE): stale "308 passed" (r6 reports 410); no row for `test_category_rules.py`.
- Carried: `python:3.11-slim` tag unpinned and chunked bodies skip the Content-Length 413 check (Dockerfile, `api/app.py`); Docker never built (AC-21, AC-20 in Docker unverified).
- D-15 "byte-identical except kind" and "410 tests pass, veri-verify exit 0" not independently checked.

## AC coverage (touched this round)
- AC-2/3 `eval/benchmark.py:220-237` (B-20) · AC-4 `thai_id.py:15-33` · AC-5 `phone.py:30-42` (B-19) · AC-6 `email.py:30-38` (B-18) · AC-7 `credit_card.py:48-56` (B-17, V-3)
- AC-8 `bank_account.py:62-96` · AC-9 `secrets.py:66-89` (B-17) · AC-10 `tests/detectors/test_redos.py` · AC-12 B-17, B-18 · AC-18 `eval/run.py:100-110` (open) · AC-19 `eval/run.py:106` · AC-22 `eval/verify.py:19-39`

### Second brain
- 2026-12-01 r6: Reject. B-17 public-key fail-open, B-18 email over-suppression, B-19 66-phone taken as bank, B-20 contract drift, B-21 guideline contradiction, B-22 holdout domains.
- Lesson: category exclusion rules need bypass tests (PII placed next to the excluded construct).
- Open: V-3, V-4, AC-18 unmet/unverified, Docker unbuilt, be branch unmerged. Cost not measured.
