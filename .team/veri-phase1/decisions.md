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
