# VERI Phase 1: decisions already made by the user (binding; do not re-ask)

Source: grill session with the user. These override the researcher's [assumed] choices where they differ.
Source plan (Thai): https://claude.ai/artifact/Hqw1T7pcRoSwLFLrbRDrM5

1. Order: threat taxonomy + eval benchmark first, then regex-based Layer 1. NER (names, addresses, license plates, orgs) is OUT of scope for this task.
2. Stack: Python 3.11, FastAPI, uvicorn, uv, pytest. Detectors in a separate package `veri.detectors`; API layer separate.
3. Benchmark: JSONL, one sample per line: {id, text, lang, labels:[{type,start,end}], source, verified}. 500 LLM-drafted samples for the user to review (verified=false until reviewed), grown to 1,000-2,000 later (not now). Include messy forms (spaces, Thai digits, typos, mixed Thai-English) and hard negatives (e.g. 13-digit numbers that are not national IDs). Kept separate from any training data.
4. MVP regex detectors: Thai national ID (13 digits + checksum; Thai digits; spaces/dashes), Thai phone (mobile + landline), email, credit card (Luhn), bank account (ONLY with a context keyword nearby), secrets (AWS/OpenAI/Stripe/GitHub keys, private key blocks, connection strings).
5. API: POST /v1/guard/input. Response {request_id, action, latency_ms, detections:[{type,confidence,span}], sanitized_text, mask_map}. Actions: ALLOW, LOG_ONLY, MASK, BLOCK. Profiles:
   - `monitor`: all LOG_ONLY, text unchanged, but `action` reports what `strict_pdpa` would have done.
   - `strict_pdpa`: national ID, credit card, secrets = BLOCK or MASK (PM/architect pick per type and record in an ADR); phone, email = MASK.
   Reversible masking placeholders like [THAI_ID_1] + mask_map. JSON-lines audit log. Privacy Mode (no raw text stored in logs) ON by default. Health check endpoint.
6. Definition of done, all measured on the human-reviewed benchmark: F1 >= 92% on regex-covered types; false-positive rate < 3% on hard negatives; p95 < 25 ms per request on CPU inside Docker for prompts up to ~2,000 chars; CPU-only Docker image gives a working /v1/guard/input in < 15 min on a fresh machine; ONE command (pytest + benchmark script) reruns everything.

Other: no UI, backend only. Never deploy. Dev machine has an RTX 4060 but Phase 1 needs no GPU.

## Confirmed by the user after architect r1 (binding)
- D-5: per-detection `action` field added to the response shape: CONFIRMED.
- D-6: `profile` optional, default `strict_pdpa` (fail closed): CONFIRMED.
- D-8: benchmark JSONL gets optional `tags` field (messy_*, hard_negative): CONFIRMED.
- D-10: eval scores all rows; DoD claimed only from `veri-eval --require-verified` exit 0; one command `uv run veri-verify`: CONFIRMED.

## Confirmed by the user after code review r1 (binding)
- V-1 / D-2: a 13-digit number in Thailand is a national ID, not a credit card. A 13-digit number that passes both Luhn and the Thai ID checksum is THAI_ID, not CREDIT_CARD. ACCEPTED (user's wording: "13 digits in Thailand is already the national ID, not a credit card"; whether ANY 13-digit run, even with a bad ID checksum, should skip the card detector is not yet answered).
- V-2 / D-3: six extra `hn_*` benchmark family tags beyond the 5-tag vocabulary: ACCEPTED.
- V-1 final (user, corrects the earlier note): a 13-digit number is a Thai national ID only if it passes the national ID checksum. A 13-digit number that fails the ID checksum is NOT an ID and must still go through the other detectors (card, bank account, phone, ...). A 13-digit number that passes the ID checksum is THAI_ID, never CREDIT_CARD, even if it also passes Luhn. This is what the code already does: no change.

## Confirmed by the user after code review r7 (binding)
- V-3 (2026-12-01): D-18 REJECTED. User (translated): the national ID checksum is itself the proof of an ID; a 13-digit number that fails it must go on to be validated against the credit card conditions. So 13 digits are judged by the same card conditions as 14-19 digits (grouping rule, Luhn), no leading-4 requirement; a number passing the ID checksum stays THAI_ID. Same as V-1 final. To do: credit_card.py, tests, docs/annotation-guideline.md, taxonomy.
- V-5 (2026-12-01): ACCEPTED the recommendation. A PUBLIC KEY block or SSH key never suppresses SECRET, CREDIT_CARD or THAI_ID matches; only EMAIL may be suppressed there (this also keeps PHONE and BANK_ACCOUNT). Accepted cost: some real public keys may be masked. Narrows D-21. To do: public_key.py, registry.py, tests.
- D-15..D-30 (2026-12-01): APPROVED by the user as shown in a summary table, except D-18 (rejected, V-3) and D-21 (narrowed by V-5). Full text per id: handoff/4-backend-dev-r6.json (D-15..D-20) and 4-backend-dev-r7.json (D-16, D-19, D-21..D-30; the r7 text wins where an id repeats). Accepted risks named to the user: bank 60/40 window and typo keywords; `โอน 1234-567-890` is not detected; email not detected in SCP/userinfo forms incl. `a@example.com:pa/ss`; placeholder passwords password/passwd/changeme/example/dummy are not secrets; phone extension stays unmasked.
- D-28: data/holdout_v1.jsonl is a DEV set; DoD only from a fresh blind holdout_v2 with user-verified labels.
- V-6 (2026-12-01): APPROVED. A number starting with 0 is never CREDIT_CARD (any length), so a 0X phone followed by extra digits is not blocked as a card. Barcodes, timestamps and +66 forms can still match; accepted.
- B-23 (2026-12-01): ACCEPTED as a known limitation. A 0X phone followed by more digit groups can still be CREDIT_CARD from a later group (e.g. `081-234-5678 005 007`); under strict_pdpa the request is blocked (over-block, no leak). Revisit only if holdout_v2 shows it matters.
- B-24 (2026-12-01): connection-string passwords follow D-19 strictly. Exempt only an exact, case-insensitive password of password/passwd/changeme/example/dummy. Remove the substring exemption (your/example/dummy/changeme/placeholder) and the repeated-character exemption. No `your_` prefix or all-same-character exemption. API-key placeholder markers (D-30) unchanged.
- D-36 (2026-12-01): APPROVED. Existing THAI_ID rules unchanged. Add a second pass: on one line, remove runs of space, dash and dot between digits; if the whole chain is exactly 13 digits and passes the checksum, it is THAI_ID. The second pass skips numbers starting with 0. Accepted limitation: an unusually grouped ID followed by another number is still missed. (Replaces the architect r3 limitation D-36.)
- V-7 (2026-12-01): APPROVED. (a) When a second-pass THAI_ID partially overlaps another detection (phone, email or other), mask the union as one span reported as THAI_ID, so no detected part stays visible. (b) An unusually grouped ID preceded by another number in the same chain, and therefore missed, is an accepted limitation.
- V-8 (2026-12-01): APPROVED. The V-7 union rule also applies to first-pass THAI_ID: any overlap with another detection is masked as one union span; SECRET or CREDIT_CARD in the overlap keeps its type so the action stays BLOCK; otherwise THAI_ID.
- V-9 (2026-12-01): APPROVED. The union rule applies to every overlapping pair, not only THAI_ID: overlapping (not merely touching) detections are masked as one union span. If it contains SECRET or CREDIT_CARD that type is kept (BLOCK); otherwise the highest-priority type of the existing PRIORITY order. Replaces the V-7/V-8 special cases.
- holdout_v2 (2026-12-01): the user APPROVED holdout-v2-brief.md as drafted: 6 blind writer subagents, one per domain; numeric hard negatives are not filtered against checksums except the two tags that require it; the user verifies labels.
- holdout_v2 verification (2026-12-01): APPROVED. The user edits markup (and kind/tags) in holdout-v2-review/, then names the verified rows or domains and a reviewer; holdout-v2-apply.py applies it, refuses text changes, and sets verified=true only for named rows. veri-eval --require-verified runs on v2 once, after all rows are verified. v2 is single-use: a fix made from its results turns it into a dev set.
- Phase 1 result (2026-12-01): the user ACCEPTED the holdout_v2 result as the Phase 1 result and recorded as DoD NOT MET: BANK_ACCOUNT F1 0.912 < 0.92 (recall 0.847, 27 of 177 missed); hard-negative FPR 0.033 (10/300) >= 0.03. Other five types passed (holdout-v2-eval.txt). Fixes move to a later round; a fix informed by this result needs a blind verified holdout_v3 before any DoD claim. The Docker items of the DoD are untested. This is not an answer to the Human gate.
